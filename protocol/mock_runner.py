#!/usr/bin/env python3
"""Linux protocol mock for trusted fixtures. A working copy is not a sandbox."""

import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import uuid


SESSION_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")


def valid_id(value):
    return isinstance(value, str) and SESSION_ID.fullmatch(value) is not None


def validate_request(req):
    if not isinstance(req, dict):
        raise ValueError("request must be a JSON object")
    sid = req.get("session_id", uuid.uuid4().hex)
    if not valid_id(sid):
        raise ValueError("invalid session_id")
    snapshot = req.get("snapshot_path")
    if not isinstance(snapshot, str) or not snapshot or "\x00" in snapshot:
        raise ValueError("snapshot_path must be a non-empty path")
    snapshot = Path(snapshot).resolve(strict=True)
    if not snapshot.is_dir():
        raise ValueError("snapshot_path must be a directory")
    argv = req.get("command")
    if (not isinstance(argv, list) or not argv or not argv[0]
            or not all(isinstance(arg, str) and "\x00" not in arg for arg in argv)):
        raise ValueError("command must be a non-empty string array with an executable")
    timeout = req.get("timeout_ms", 10000)
    if type(timeout) is not int or not 1 <= timeout <= 2147483647:
        raise ValueError("timeout_ms must be an integer in [1, 2147483647]")
    root = req.get("work_root", "")
    if not isinstance(root, str) or "\x00" in root:
        raise ValueError("work_root must be a path string")
    root = Path(root or tempfile.gettempdir()).resolve()
    registry = registry_path()
    if any(p == snapshot or snapshot in p.parents for p in (root, registry)):
        raise ValueError("session storage must be outside the snapshot")
    return sid, snapshot, argv, timeout, root


def registry_path():
    return Path(tempfile.gettempdir()).resolve() / f"schrodinger-mock-index-{os.getuid()}"


@contextmanager
def locked_registry():
    index = registry_path()
    index.mkdir(mode=0o700, exist_ok=True)
    fd = os.open(index, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("mock session index must be private to the current user")
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield index
    finally:
        os.close(fd)


def remove_session(record, entry):
    # Only a directory created by this runner and recorded in the private index.
    directory = Path(entry["directory"])
    try:
        info = directory.lstat()
    except FileNotFoundError:
        pass
    else:
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
                or (info.st_dev, info.st_ino) != (entry["device"], entry["inode"])):
            raise ValueError("session directory identity changed; refusing cleanup")
        shutil.rmtree(directory)
    record.unlink()


@contextmanager
def session_view(sid, root):
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    info = root.stat()
    private_writes = info.st_uid == os.getuid() and not info.st_mode & 0o022
    sticky_tmp = info.st_uid in (0, os.getuid()) and info.st_mode & stat.S_ISVTX
    if not (private_writes or sticky_tmp):
        raise ValueError("work_root must be user-owned without shared writes, or a trusted sticky temporary directory")
    with locked_registry() as index:
        record = index / (sid + ".json")
        if record.exists():
            raise ValueError("session_id already exists; read and clean up the previous view first")
        directory = Path(tempfile.mkdtemp(prefix="schrodinger-mock-", dir=root))
        info = directory.stat()
        entry = {"directory": str(directory), "device": info.st_dev, "inode": info.st_ino}
        try:
            handle = record.open("x", encoding="utf-8")
            try:
                fcntl.flock(handle, fcntl.LOCK_EX)
                json.dump(entry, handle)
                handle.flush()
            except BaseException:
                handle.close()
                record.unlink()
                raise
        except BaseException:
            directory.rmdir()
            raise
    try:
        yield directory / "merged"
    except BaseException:
        with locked_registry():
            remove_session(record, entry)
        raise
    finally:
        handle.close()


def cleanup(sid=None, view=None):
    with locked_registry() as index:
        if view is not None:
            # Backward-compatible lookup only. Never delete a path supplied by the caller.
            matches = (p for p in index.glob("*.json")
                       if Path(json.loads(p.read_text())["directory"]) / "merged" == Path(view).absolute())
            record = next(matches, None)
            if record is None:
                raise ValueError("unknown view_path; use cleanup --session for idempotent cleanup")
            sid = record.stem
        if not valid_id(sid):
            raise ValueError("invalid session_id")
        record = index / (sid + ".json")
        if not record.exists():
            return {"ok": True, "session_id": sid, "removed": False}
        with record.open(encoding="utf-8") as handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise ValueError("session is still executing") from None
            remove_session(record, json.load(handle))
        return {"ok": True, "session_id": sid, "removed": True}


def launch_error(message, sid=""):
    return dict(session_id=sid, status="launch_error", exit_code=-1, duration_ms=0,
                stdout="", stderr="", view_path="", error_msg=str(message))


def run_exec(req):
    try:
        sid, snapshot, argv, timeout, root = validate_request(req)
    except (ValueError, OSError, RuntimeError) as exc:
        sid = req.get("session_id") if isinstance(req, dict) else None
        return launch_error(exc, sid if valid_id(sid) else "")
    result = launch_error("", sid)
    start = time.monotonic()
    try:
        with session_view(sid, root) as view:
            shutil.copytree(snapshot, view, symlinks=True)
            with subprocess.Popen(argv, cwd=view, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, start_new_session=True) as proc:
                try:
                    stdout, stderr = proc.communicate(timeout=timeout / 1000)
                    status = "ok" if proc.returncode == 0 else "nonzero_exit"
                except subprocess.TimeoutExpired:
                    # The process group ID remains the child's original PID even if its leader exits.
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    stdout, stderr = proc.communicate()
                    status = "timeout"
                result.update(status=status, exit_code=-1 if status == "timeout" else proc.returncode,
                              stdout=stdout.decode("utf-8", errors="replace"),
                              stderr=stderr.decode("utf-8", errors="replace"), view_path=str(view),
                              error_msg="process group exceeded timeout_ms" if status == "timeout" else "")
    except (OSError, ValueError, RuntimeError) as exc:
        result = launch_error(exc, sid)
    result["duration_ms"] = int((time.monotonic() - start) * 1000)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="subcommand", required=True)
    execute = commands.add_parser("exec")
    execute.add_argument("--request", default="-", help="JSON file path or - for stdin")
    clean = commands.add_parser("cleanup")
    key = clean.add_mutually_exclusive_group(required=True)
    key.add_argument("--session", help="session_id returned by exec")
    key.add_argument("--view", help="compatibility option for an existing registered view")
    args = parser.parse_args()
    if args.subcommand == "exec":
        try:
            raw = sys.stdin.buffer.read() if args.request == "-" else Path(args.request).read_bytes()
            result = run_exec(json.loads(raw.decode("utf-8")))
        except (ValueError, OSError, RuntimeError) as exc:
            result = launch_error(exc)
        print(json.dumps(result))
        return 0
    try:
        print(json.dumps(cleanup(sid=args.session, view=args.view)))
        return 0
    except (ValueError, OSError, RuntimeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
