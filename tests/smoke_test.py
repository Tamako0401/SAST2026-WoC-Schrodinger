#!/usr/bin/env python3
"""CTest smoke test of starter binaries and the Linux mock's public protocol."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time


RESULT_FIELDS = {"session_id", "status", "exit_code", "duration_ms", "stdout", "stderr", "view_path", "error_msg"}


def check_result(result, status, exit_code):
    assert set(result) == RESULT_FIELDS, result
    assert (result["status"], result["exit_code"]) == (status, exit_code), result
    assert type(result["duration_ms"]) is int and result["duration_ms"] >= 0, result
    if status == "launch_error":
        assert result["error_msg"] and result["view_path"] == "", result


def running_group_members(pgid):
    running = []
    for statfile in Path("/proc").glob("[0-9]*/stat"):
        try:
            # Fields after the final ')' start with state, parent PID, process-group ID.
            fields = statfile.read_text(errors="replace").rsplit(")", 1)[1].split()
            if int(fields[2]) == pgid and fields[0] not in {"Z", "X"}:
                running.append(statfile.parent.name)
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
    return running


def test_mock(repo, mock_cmd, sample, tmp):
    env = dict(os.environ, TMPDIR=str(tmp))
    root = tmp / "custom sessions"

    def cli(*args, stdin=None, code=0, cwd=repo):
        result = subprocess.run([*mock_cmd, *args], cwd=cwd, env=env, input=stdin,
                                capture_output=True, text=True, timeout=12)
        assert result.returncode == code, (result.stdout, result.stderr)
        return json.loads(result.stdout)

    def execute(req):
        return cli("exec", "--request", "-", stdin=json.dumps(req))

    def clean(sid, removed=True):
        assert cli("cleanup", "--session", sid, cwd=tmp) == {
            "ok": True, "session_id": sid, "removed": removed}

    # Exercise the same unmodified, relative-path request used by the quick start.
    assert sample == json.loads((repo / "protocol/examples/exec_request.json").read_text())
    source = repo / sample["snapshot_path"]
    before = {p.relative_to(source): p.read_bytes() for p in source.rglob("*") if p.is_file()}
    result = execute(sample)
    check_result(result, "ok", 0)
    assert result["session_id"] == sample["session_id"] and "build/output" in result["stdout"]
    view = Path(result["view_path"])
    assert (view / "build/output").is_file() and not (view / "README.md").exists()
    assert before == {p.relative_to(source): p.read_bytes() for p in source.rglob("*") if p.is_file()}
    check_result(execute(sample), "launch_error", -1)
    assert view.is_dir()
    clean(result["session_id"])
    clean(result["session_id"], removed=False)
    assert not view.parent.exists()

    # File transport + custom work_root, followed by cleanup from a different cwd.
    req = dict(session_id="exit7", snapshot_path=str(repo / "fixtures/stage1"),
               command=["bash", "exit7.sh"], timeout_ms=3000, work_root=str(root))
    request_file = tmp / "request.json"
    request_file.write_text(json.dumps(req))
    result = cli("exec", "--request", str(request_file))
    check_result(result, "nonzero_exit", 7)
    assert "code 7" in result["stderr"]
    view = Path(result["view_path"])
    assert root == view.parent.parent
    clean(req["session_id"])
    assert not view.parent.exists()

    # Run the fixture with an observed group leader and background member.
    # Zombies are already stopped, and container PID 1 may reap them asynchronously.
    command = ["bash", "-c", 'bash timeout_bg.sh & p=$!; echo "$$ $p" > pids; wait "$p"']
    result = execute(dict(req, session_id="timeout", command=command, timeout_ms=700))
    check_result(result, "timeout", -1)
    assert "spawning background sleeper" in result["stdout"]
    pgid, child = map(int, (Path(result["view_path"]) / "pids").read_text().split())
    assert pgid > 1 and child > 1 and child != pgid
    deadline = time.monotonic() + 2
    while running_group_members(pgid) and time.monotonic() < deadline:
        time.sleep(.02)
    assert not running_group_members(pgid), "timed-out group still has a live process"
    clean("timeout")

    # Invalid transport/fields and failed spawn return protocol errors without leaking views.
    check_result(cli("exec", stdin="{"), "launch_error", -1)
    check_result(cli("exec", "--request", str(tmp / "missing.json")), "launch_error", -1)
    for bad in (None, dict(req, command=[7]), dict(req, timeout_ms=True), dict(req, timeout_ms=0),
                dict(req, session_id="../invalid"), dict(req, snapshot_path=str(tmp / "missing")),
                dict(req, command=["./missing-executable"])):
        check_result(execute(bad), "launch_error", -1)
    clean(req["session_id"], removed=False)
    assert not list(root.iterdir()), "failed requests leaked session directories"

    # An unrelated directory is never a cleanup target, even with a similar name.
    unrelated = tmp / "schrodinger-mock-unrelated" / "merged"
    unrelated.mkdir(parents=True)
    assert cli("cleanup", "--view", str(unrelated), code=1)["ok"] is False and unrelated.exists()

    # Cleanup and duplicate launches cannot take over a running session.
    active_req = dict(req, session_id="active",
                      command=["bash", "-c", "touch ready; while ! test -e finish; do sleep .05; done"],
                      timeout_ms=8000)
    request_file.write_text(json.dumps(active_req))
    with subprocess.Popen([*mock_cmd, "exec", "--request", str(request_file)], env=env, cwd=repo,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as active:
        deadline = time.monotonic() + 4
        ready = None
        while ready is None and time.monotonic() < deadline:
            ready = next(root.glob("schrodinger-mock-*/merged/ready"), None)
            if ready is None:
                time.sleep(.02)
        assert ready is not None, "active session did not start"
        try:
            assert cli("cleanup", "--session", "active", code=1)["ok"] is False
            check_result(execute(active_req), "launch_error", -1)
            other = execute(dict(req, session_id="other"))
            check_result(other, "nonzero_exit", 7)
            assert cli("cleanup", "--view", other["view_path"])["ok"] is True
        finally:
            (ready.parent / "finish").touch()
        stdout, stderr = active.communicate(timeout=5)
        assert active.returncode == 0, stderr
        check_result(json.loads(stdout), "ok", 0)
    clean("active")
    assert not list(root.iterdir())


def main():
    parser = argparse.ArgumentParser()
    for key in ("engine", "runtime", "mock-runner", "repo-root"):
        parser.add_argument("--" + key, required=True, type=Path)
    args = parser.parse_args()

    def binary(path, command):
        return subprocess.run([str(path.resolve()), command], check=True, capture_output=True,
                              text=True, timeout=5).stdout

    assert "schrodinger" in binary(args.engine, "--version")
    assert json.loads(binary(args.runtime, "--ping"))["ok"] is True
    sample = json.loads(binary(args.engine, "protocol-sample"))
    with tempfile.TemporaryDirectory(prefix="schrodinger-smoke-") as tmp:
        test_mock(args.repo_root.resolve(), [sys.executable, str(args.mock_runner.resolve())], sample, Path(tmp))
    print("Starter smoke test PASSED.")


if __name__ == "__main__":
    main()
