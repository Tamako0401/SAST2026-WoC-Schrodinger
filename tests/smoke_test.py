#!/usr/bin/env python3
"""
Starter Repo Smoke Test (run via `ctest --test-dir build --output-on-failure`).

Verifies:
  1. Both `schrodinger` (C++ engine) and `schrodinger-runtime` (Linux executor) compiled and respond.
  2. Engine protocol serialization matches Mock Runner's expected JSON format.
  3. Mock Runner executes `fixtures/sample_project/build.sh` in isolation without mutating the source fixture.
  4. Mock Runner distinguishes exit 0, exit 7, and timeout with process-group cleanup.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path


def run(cmd, stdin_text=None):
    return subprocess.run(cmd, input=stdin_text, capture_output=True, text=True, check=False)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", required=True)
    parser.add_argument("--runtime", required=True)
    parser.add_argument("--mock-runner", required=True)
    parser.add_argument("--repo-root", required=True)
    args = parser.parse_args()

    repo = Path(args.repo_root).resolve()
    sample_project = repo / "fixtures" / "sample_project"
    stage1_dir = repo / "fixtures" / "stage1"

    # 1. Binary version / ping checks
    r_eng = run([args.engine, "--version"])
    assert r_eng.returncode == 0 and "schrodinger" in r_eng.stdout, f"Engine --version failed: {r_eng.stderr}"

    r_rt = run([args.runtime, "--ping"])
    assert r_rt.returncode == 0, f"Runtime --ping failed: {r_rt.stderr}"
    rt_ping = json.loads(r_rt.stdout)
    assert rt_ping.get("ok") is True, f"Unexpected runtime ping payload: {rt_ping}"

    # 2. Sample protocol request from C++ engine -> Mock Runner on sample_project/build.sh
    r_req = run([args.engine, "protocol-sample"])
    assert r_req.returncode == 0, f"Engine protocol-sample failed: {r_req.stderr}"
    req = json.loads(r_req.stdout)
    req["snapshot_path"] = str(sample_project)

    r_exec = run([sys.executable, args.mock_runner, "exec", "--request", "-"], stdin_text=json.dumps(req))
    assert r_exec.returncode == 0, f"Mock runner exec failed: {r_exec.stderr}"
    res = json.loads(r_exec.stdout)
    assert res["status"] == "ok" and res["exit_code"] == 0, f"Unexpected build.sh result: {res}"

    view = Path(res["view_path"])
    assert (view / "build" / "output").is_file(), "Expected build/output inside isolated view"
    assert not (view / "README.md").exists(), "Expected README.md deleted inside isolated view"
    assert (sample_project / "README.md").is_file(), "Source fixture README.md must remain untouched!"
    assert not (sample_project / "build").exists(), "Source fixture must not contain build/"

    run([sys.executable, args.mock_runner, "cleanup", "--view", str(view)])
    assert not view.exists(), "Mock runner cleanup did not remove view directory"

    # 3. Stage 1 exit 7 & timeout behavior via Mock Runner
    req_exit7 = {
        "session_id": "smoke-exit7",
        "snapshot_path": str(stage1_dir),
        "command": ["bash", "exit7.sh"],
        "timeout_ms": 3000,
    }
    res7 = json.loads(run([sys.executable, args.mock_runner, "exec", "--request", "-"], stdin_text=json.dumps(req_exit7)).stdout)
    assert res7["status"] == "nonzero_exit" and res7["exit_code"] == 7, f"Expected exit 7: {res7}"
    run([sys.executable, args.mock_runner, "cleanup", "--view", res7["view_path"]])

    req_timeout = {
        "session_id": "smoke-timeout",
        "snapshot_path": str(stage1_dir),
        "command": ["bash", "timeout_bg.sh"],
        "timeout_ms": 400,
    }
    res_to = json.loads(run([sys.executable, args.mock_runner, "exec", "--request", "-"], stdin_text=json.dumps(req_timeout)).stdout)
    assert res_to["status"] == "timeout", f"Expected timeout status: {res_to}"
    run([sys.executable, args.mock_runner, "cleanup", "--view", res_to["view_path"]])

    print("Starter smoke test PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
