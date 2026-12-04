#!/usr/bin/env python3
"""Run a public stage against real contestant executables. Linux, stdlib only."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path


FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def equal(actual, expected, label):
    require(actual == expected, f"{label}: expected {expected!r}, got {actual!r}")


def files(root):
    """Host observations include empty directories and raw file contents."""
    return {p.relative_to(root).as_posix(): None if p.is_dir() else p.read_bytes()
            for p in root.rglob("*") if p.relative_to(root).parts[0] != ".schrodinger"}


def changes(entries):
    result = {e["rel_path"]: (e["kind"], e["is_dir"]) for e in entries}
    equal(len(result), len(entries), "unique diff paths")
    return result


class Case:
    def __init__(self, root, engine, runtime):
        self.root = root
        self.engine = str(engine)
        self.runtime = str(runtime)
        self.ws = root / "workspace"
        shutil.copytree(FIXTURES / "sample_project", self.ws)
        self.env = dict(os.environ, SCHRODINGER_RUNTIME=self.runtime,
                        PATH=str(runtime.parent) + os.pathsep + os.environ["PATH"])
        for key in ("HOME", "XDG_STATE_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "TMPDIR"):
            path = root / key.lower()
            path.mkdir()
            self.env[key] = str(path)

    def call(self, *args, stdin=None, reject=False, payload=True):
        r = subprocess.run(args, input=stdin, capture_output=True, text=True,
                           cwd=self.root, env=self.env, timeout=12)
        summary = f"{' '.join(str(a) for a in args)}\nexit={r.returncode}\n{r.stderr}\n{r.stdout}"
        require(r.returncode >= 0 and ((r.returncode != 0) == reject), summary)
        if not payload:
            return
        try:
            response = json.loads(r.stdout)
        except ValueError as error:
            raise AssertionError(f"expected one JSON object\n{summary}") from error
        require(isinstance(response, dict), summary)
        return response

    def cli(self, *args, **kw):
        return self.call(self.engine, *args, **kw)

    def install(self, *names):
        for name in names:
            shutil.copy2(FIXTURES / name, self.ws)

    def init(self):
        self.cli("init", str(self.ws), payload=False)

    def run(self, *argv, status="ok", timeout=5000):
        r = self.cli("run", "--workspace", str(self.ws), "--timeout", str(timeout), "--", *argv)
        equal(r["status"], status, "run status")
        require(isinstance(r["session_id"], str) and r["session_id"], "missing session_id")
        return r

    def fork(self, name, base="world0"):
        self.cli("fork", base, "--name", name, payload=False)

    def execute(self, world, *argv, status="ok"):
        r = self.cli("exec", world, "--", *argv)
        equal(r["status"], status, f"{world}: {argv}")
        return r

    def merge(self, left, right, dest, reject=False):
        return self.cli("merge", left, right, "--into", dest, reject=reject, payload=reject)

    @contextmanager
    def direct(self, argv, timeout=5000, cleanup_required=False):
        sid = "public-" + uuid.uuid4().hex
        request = dict(session_id=sid, snapshot_path=str(self.ws), command=argv,
                       timeout_ms=timeout, work_root=str(self.root / "sessions"))
        r = self.call(self.runtime, "exec", "--request", "-", stdin=json.dumps(request))
        try:
            equal(r["session_id"], sid, "runtime session_id")
            require(type(r["duration_ms"]) is int and r["duration_ms"] >= 0, "duration_ms")
            yield r
        finally:
            if r.get("view_path"):
                # Stage 1 directory copies may use the temporary work root only.
                cleanup = subprocess.run([self.runtime, "cleanup", "--session", sid],
                                         capture_output=True, text=True, cwd=self.root,
                                         env=self.env, timeout=10)
                if cleanup_required:
                    equal(cleanup.returncode, 0, f"runtime cleanup: {cleanup.stderr}")
                    require(not Path(r["view_path"]).exists(), "view still exists after cleanup")


def live_probe(marker):
    # argv[0] is unique per case. A dead/zombie process has an empty cmdline.
    needle = marker.encode()
    for path in Path("/proc").glob("[0-9]*/cmdline"):
        try:
            if path.read_bytes().split(b"\0", 1)[0] == needle:
                return path.parent
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
    return None


def stage1(c):
    c.install("stage1/ok.sh", "stage1/exit7.sh", "stage1/timeout_probe.sh")
    original = files(c.ws)
    c.init()
    sessions = set()
    for mode in ("runtime", "engine"):
        marker = "schrodinger-probe-" + uuid.uuid4().hex
        for argv, status, code in [
            (["bash", "ok.sh"], "ok", 0),
            (["bash", "exit7.sh"], "nonzero_exit", 7),
            (["./missing-executable"], "launch_error", None),
            (["bash", "timeout_probe.sh", marker], "timeout", None),
        ]:
            ms = 550 if status == "timeout" else 4000
            if mode == "runtime":
                with c.direct(argv, ms) as r:
                    check_execution(r, status, code, marker)
            else:
                r = c.run(*argv, status=status, timeout=ms)
                check_execution(r, status, code, marker)
                require(r["session_id"] not in sessions, "run reused session ID")
                sessions.add(r["session_id"])
    equal(files(c.ws), original, "real workspace after stage 1")


def check_execution(r, status, code, marker):
    equal(r["status"], status, "command status")
    if code is not None:
        equal(r["exit_code"], code, "command exit code")
    if status == "ok":
        require("stage1 ok" in r["stdout"], "missing command stdout")
    elif status == "nonzero_exit":
        require("code 7" in r["stderr"], "missing command stderr")
    elif status == "launch_error":
        require(r["error_msg"], "missing launch diagnostic")
    elif status == "timeout":
        require("probe-ready" in r["stdout"], "probe did not start before timeout")
        require(live_probe(marker) is None, f"background process survived timeout: {marker}")


def host_mounts():
    for record in Path("/proc/self/mountinfo").read_text().splitlines():
        mount, fs = record.split(" - ", 1)
        fields = mount.split()
        location = fields[4]
        for escaped, literal in [(r"\040", " "), (r"\011", "\t"),
                                 (r"\012", "\n"), (r"\134", "\\")]:
            location = location.replace(escaped, literal)
        major, minor = map(int, fields[2].split(":"))
        yield Path(location), fs.split()[0], os.makedev(major, minor)


@contextmanager
def scratch(stage):
    root = Path(tempfile.mkdtemp(prefix=f"schrodinger-stage{stage}-")).resolve()
    try:
        yield root
    finally:
        # Never traverse a mount left by a failed contestant implementation.
        cause = sys.exc_info()[1]
        try:
            busy = [p for p, _, _ in host_mounts() if root == p or root in p.parents]
        except (OSError, ValueError) as error:
            raise AssertionError(f"cannot inspect mount table; retained {root}: {error}") from error
        if busy:
            raise AssertionError(f"{cause or 'runtime left mounts'}; retained {root}; "
                                 f"unmount these views before removal: {busy}") from cause
        shutil.rmtree(root)


def stage2(c):
    c.install("stage2/changes.sh")
    binary = c.ws / "assets/sample.bin"
    binary.write_bytes(b"\0\xff\x01")
    os.utime(binary, (1600000000, 1600000000))
    before = files(c.ws)
    ambient = {device for _, fs, device in host_mounts() if fs == "overlay"}
    probe = "bash changes.sh && stat -f -c 'workspace_fs=%T' . && stat -c 'workspace_dev=%d' ."
    with c.direct(["bash", "-c", probe], cleanup_required=True) as r:
        equal(r["status"], "ok", "runtime overlay execution")
        view = Path(r["view_path"]).resolve()
        lines = r["stdout"].splitlines()
        require("workspace_fs=overlayfs" in lines, "command cwd did not use Linux OverlayFS")
        devices = [int(line.split("=")[1]) for line in lines if line.startswith("workspace_dev=")]
        require(len(devices) == 1 and devices[0] not in ambient,
                f"workspace used an existing host overlay instead of a session overlay: {devices}")
        equal((view / "assets/sample.bin").read_bytes(), b"\0\xff\x02", "view content")
        equal(files(c.ws), before, "lowerdir before cleanup")
    equal(files(c.ws), before, "lowerdir after cleanup")
    c.init()
    sid = c.run("bash", "changes.sh")["session_id"]
    other = c.run("bash", "-c", "test ! -e build/output && test ! -e empty && bash changes.sh")["session_id"]
    require(other != sid, "independent sessions must have different IDs")
    delta = changes(c.cli("diff", sid)["changes"])
    require("assets/icon.txt" not in delta, "byte-identical rewrite appeared in diff")
    require(set(delta) <= {"README.md", "config.json", "assets/sample.bin", "empty",
                           "build/output", "build"}, f"unexpected diff entries: {delta}")
    for path, expected in {"README.md": ("deleted", False), "config.json": ("modified", False),
                           "assets/sample.bin": ("modified", False), "empty": ("added", True),
                           "build/output": ("added", False)}.items():
        equal(delta.get(path), expected, path)
    equal(files(c.ws), before, "workspace before commit")
    c.cli("commit", sid, "--path", "build/output", payload=False)
    expected_tree = dict(before)
    expected_tree.update({"build": None, "build/output": b"compiled-artifact-v1\n"})
    equal(files(c.ws), expected_tree, "selective commit")
    c.cli("commit", sid, "--path", "empty", payload=False)
    expected_tree["empty"] = None
    equal(files(c.ws), expected_tree, "unselected change remained available for a later commit")
    c.cli("rollback", sid, payload=False)
    equal(files(c.ws), expected_tree, "rollback undid earlier accepted paths")
    binary.write_bytes(b"external edit")
    after_external = files(c.ws)
    c.cli("commit", other, "--path", "README.md", "--path", "assets/sample.bin",
          reject=True, payload=False)
    equal(files(c.ws), after_external, "preflight wrote before checking all paths")
    c.cli("rollback", other, payload=False)
    equal(files(c.ws), after_external, "rollback changed real files")
    c.cli("commit", other, "--path", "config.json", reject=True, payload=False)


def stage3(c):
    c.install("stage3/solution_a.sh", "stage3/solution_b.sh")
    original = files(c.ws)
    c.init()
    c.fork("A")
    c.fork("B")
    c.execute("A", "bash", "solution_a.sh")
    c.execute("B", "bash", "solution_b.sh")
    sides = c.cli("compare", "A", "B")
    left = changes(sides["left_changes"])
    right = changes(sides["right_changes"])
    equal(left, {p: ("modified", False) for p in ("README.md", "config.json", "src/main.cpp")},
          "A changes relative to shared origin")
    equal(right, {"README.md": ("deleted", False), "config.json": ("modified", False)},
          "B changes relative to shared origin")
    c.fork("A1", "A")
    c.execute("A1", "bash", "-c", 'grep -q "Reviewed by A" README.md && echo child > marker')
    c.fork("A2", "A1")
    c.execute("A2", "bash", "-c", "test -f marker && echo grandchild >> marker")
    for name, command in [("A1", 'test "$(cat marker)" = child'),
                          ("A", 'test ! -e marker && grep -q "Reviewed by A" README.md'),
                          ("B", 'test ! -e marker && test ! -e README.md'),
                          ("world0", 'test -f README.md && ! grep -q "Reviewed by A" README.md')]:
        # Only forked names are mutable. Inspect world0 through a disposable fork.
        if name == "world0":
            c.fork("inspect0")
            name = "inspect0"
        c.execute(name, "bash", "-c", command)
    equal(files(c.ws), original, "multi-generation exec changed real workspace")


def conflict_paths(response):
    return {(e["rel_path"], e["kind"]) for e in response["conflicts"]}


def stage4(c):
    c.install("stage3/solution_a.sh", "stage3/solution_b.sh", "stage4/change_port.sh",
              "stage4/add_notes.sh", "stage4/healthcheck.sh", "stage4/narrow_healthcheck.sh",
              "stage4/test.sh")
    (c.ws / "test.sh").chmod(0o755)
    original = files(c.ws)
    c.init()
    c.fork("A")
    c.fork("B")
    c.execute("A", "bash", "solution_a.sh")
    c.execute("B", "bash", "solution_b.sh")
    rejected = conflict_paths(c.merge("A", "B", "blocked", reject=True))
    for pair in (("README.md", "delete_modify"), ("config.json", "modify_modify")):
        require(pair in rejected, f"expected conflict {pair}; got {rejected}")
    c.cli("fork", "blocked", "--name", "unexpected", reject=True, payload=False)

    # The actual base already contains 'shared'. Treating world0 as base would
    # spuriously conflict on that path, and would also lose the common deletion.
    c.fork("base")
    c.execute("base", "bash", "-c", "echo base > shared && rm assets/icon.txt")
    c.fork("L", "base")
    c.fork("R", "base")
    c.execute("L", "bash", "-c",
              "bash change_port.sh && echo left > shared && echo same > both && rm README.md")
    c.execute("R", "bash", "-c", "bash add_notes.sh && echo same > both && rm README.md")
    c.merge("L", "R", "D")
    merged_check = ('test "$(cat shared)" = left && test "$(cat both)" = same && '
                    'test ! -e assets/icon.txt && test ! -e README.md && '
                    'test -f deployment.txt && grep -q 9000 config.json && ./test.sh')
    result = c.execute("D", "bash", "-c", merged_check)
    equal(changes(c.cli("diff", result["session_id"])["changes"]), {}, "read-only exec diff")
    equal(files(c.ws), original, "merge wrote real files")
    c.cli("commit", result["session_id"], "--path", "config.json", "--path", "deployment.txt",
          payload=False)
    expected = dict(original)
    expected.update({"config.json": b'{"port":9000,"mode":"dev"}\n',
                     "deployment.txt": b"Deployment checklist\n"})
    equal(files(c.ws), expected, "world0-based selective commit from verified D")

    # These independent merge nodes share L and R as incomparable nearest bases.
    c.fork("L_more", "L")
    c.fork("R_more", "R")
    c.execute("L_more", "bash", "-c", "touch extra_left")
    c.execute("R_more", "bash", "-c", "touch extra_right")
    c.merge("L_more", "R", "west")
    c.merge("L", "R_more", "east")
    ambiguous = c.merge("west", "east", "ambiguous", reject=True)
    require(any(row["kind"] == "ambiguous_lca" for row in ambiguous["conflicts"]),
            f"missing ambiguous LCA diagnostic: {ambiguous}")
    c.cli("fork", "ambiguous", "--name", "not_created", reject=True, payload=False)
    c.execute("west", "bash", "-c", "test -f extra_left && test ! -e extra_right")
    c.execute("east", "bash", "-c", "test -f extra_right && test ! -e extra_left")

    # One side removes a directory, the other edits a file inside it.
    c.fork("remove_dir")
    c.fork("edit_child")
    c.execute("remove_dir", "bash", "-c", "rm -r assets")
    c.execute("edit_child", "bash", "-c", "echo changed > assets/icon.txt")
    conflicts = conflict_paths(c.merge("remove_dir", "edit_child", "blocked_dir", reject=True))
    require(any(p in ("assets", "assets/icon.txt") and kind == "parent_child"
                for p, kind in conflicts), f"missing directory/child conflict: {conflicts}")

    # Different files can merge cleanly and still disagree at runtime.
    c.fork("port")
    c.fork("health")
    c.execute("port", "bash", "change_port.sh")
    c.execute("health", "bash", "narrow_healthcheck.sh")
    for world in ("port", "health"):
        c.execute(world, "./test.sh")
    c.merge("port", "health", "inconsistent")
    failed = c.execute("inconsistent", "./test.sh", status="nonzero_exit")
    require("SEMANTIC CONFLICT" in failed["stderr"], "expected actual port mismatch diagnostic")
    equal(files(c.ws), expected, "failed verification changed host files")


def stage5(c):
    c.init()
    original = files(c.ws)
    c.fork("good")
    c.fork("partial")
    c.execute("good", "bash", "-c", "touch ready.txt checked.txt")
    c.execute("partial", "bash", "-c", "touch ready.txt")
    ranked = c.cli("select", "--world", "partial", "--world", "good", "--tests",
                   str(FIXTURES / "stage5/tests.json"), "--min-pass", "2", "--mode", "minimal")
    actual = {row["world"]: row for row in ranked["candidates"]}
    equal(set(actual), {"good", "partial"}, "candidate measurements")
    equal(len(ranked["candidates"]), 2, "one measurement per candidate")
    for world, count in (("good", 2), ("partial", 1)):
        row = actual[world]
        equal([row["passed_tests"], row["total_tests"], row["changed_files"]], [count, 2, count],
              world)
        require(type(row["duration_ms"]) is int and row["duration_ms"] >= 90,
                f"{world}: expected elapsed test time including sleep 0.1")
    equal(ranked["order"], ["good"], "live ranking")
    equal(ranked["recommended"], "good", "live winner")
    equal(files(c.ws), original, "candidate collection changed workspace")

    dataset = json.loads((FIXTURES / "stage5/candidates_metrics.json").read_text())
    # Keep the answer key out of the input sent to select.
    metrics = c.root / "metrics.json"
    metrics.write_text(json.dumps({"candidates": dataset["candidates"]}))
    for key, expected in dataset["expected"].items():
        _, threshold, mode = key.split("_")
        result = c.cli("select", "--metrics", str(metrics), "--min-pass", threshold, "--mode", mode)
        for field in ("recommended", "order"):
            equal(result[field], expected[field], f"{key}: {field}")
    ties = json.loads((FIXTURES / "stage5/ties.json").read_text())
    metrics.write_text(json.dumps({"candidates": ties["candidates"]}))
    for mode, order in ties["expected"].items():
        result = c.cli("select", "--metrics", str(metrics), "--min-pass", "1", "--mode", mode)
        equal(result["order"], order, f"{mode} secondary and name tie-breaks")
        equal(result["recommended"], order[0], f"{mode} tie winner")


STAGES = {1: stage1, 2: stage2, 3: stage3, 4: stage4, 5: stage5}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True, choices=STAGES, type=int)
    parser.add_argument("--engine", required=True, type=Path)
    parser.add_argument("--runtime", required=True, type=Path)
    args = parser.parse_args()
    try:
        require(sys.platform.startswith("linux"), "run public acceptance on Linux")
        with scratch(args.stage) as tmp:
            case = Case(tmp, args.engine.resolve(), args.runtime.resolve())
            STAGES[args.stage](case)
    except (AssertionError, ValueError, KeyError, TypeError, OSError, subprocess.TimeoutExpired) as error:
        print(f"Stage {args.stage} FAILED: {error}", file=sys.stderr)
        return 1
    print(f"Stage {args.stage} PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
