#!/usr/bin/env python3
"""
Mock Linux Runtime Runner for Project Schrödinger (2026 WoC).

Purpose:
  Allows the C++ team to develop and test diff/commit/fork/merge/select logic
  against the official JSON protocol before the Linux team finishes OverlayFS
  mounting and namespace isolation in `runtime/`.

  Note: This mock runner uses a plain directory copy instead of OverlayFS and
  is strictly for early parallel development — final grading uses the real
  Linux executor with OverlayFS.
"""

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def run_exec(request_data: dict) -> dict:
    session_id = request_data.get("session_id") or f"mock-{int(time.time() * 1000)}"
    snapshot_path = request_data.get("snapshot_path", "")
    command = request_data.get("command", [])
    timeout_ms = int(request_data.get("timeout_ms", 10000))
    work_root = request_data.get("work_root", "")

    if not snapshot_path or not os.path.isdir(snapshot_path):
        return {
            "session_id": session_id,
            "status": "launch_error",
            "exit_code": -1,
            "duration_ms": 0,
            "stdout": "",
            "stderr": "",
            "view_path": "",
            "error_msg": f"snapshot_path does not exist or is not a directory: {snapshot_path}",
        }

    if not command or not isinstance(command, list):
        return {
            "session_id": session_id,
            "status": "launch_error",
            "exit_code": -1,
            "duration_ms": 0,
            "stdout": "",
            "stderr": "",
            "view_path": "",
            "error_msg": "command must be a non-empty list of strings",
        }

    base_parent = Path(work_root) if work_root else Path(tempfile.gettempdir())
    base_parent.mkdir(parents=True, exist_ok=True)
    session_dir = Path(tempfile.mkdtemp(prefix=f"schrodinger-mock-{session_id}-", dir=str(base_parent)))
    view_dir = session_dir / "merged"

    # Copy snapshot into isolated view (do not follow symlinks outside snapshot).
    shutil.copytree(snapshot_path, view_dir, symlinks=True)

    start = time.monotonic()
    popen_kwargs = {
        "cwd": str(view_dir),
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
    }
    if os.name == "posix":
        popen_kwargs["start_new_session"] = True

    try:
        proc = subprocess.Popen(command, **popen_kwargs)
    except OSError as exc:
        return {
            "session_id": session_id,
            "status": "launch_error",
            "exit_code": -1,
            "duration_ms": int((time.monotonic() - start) * 1000),
            "stdout": "",
            "stderr": "",
            "view_path": str(view_dir),
            "error_msg": str(exc),
        }

    timeout_sec = max(0.001, timeout_ms / 1000.0)
    timed_out = False
    try:
        stdout_text, stderr_text = proc.communicate(timeout=timeout_sec)
    except subprocess.TimeoutExpired:
        timed_out = True
        if os.name == "posix":
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except ProcessLookupError:
                pass
        else:
            proc.kill()
        stdout_text, stderr_text = proc.communicate()

    duration_ms = int((time.monotonic() - start) * 1000)

    if timed_out:
        status = "timeout"
        exit_code = -1
        error_msg = "process exceeded timeout_ms and process group was terminated"
    elif proc.returncode == 0:
        status = "ok"
        exit_code = 0
        error_msg = ""
    else:
        status = "nonzero_exit"
        exit_code = proc.returncode
        error_msg = ""

    return {
        "session_id": session_id,
        "status": status,
        "exit_code": exit_code,
        "duration_ms": duration_ms,
        "stdout": stdout_text,
        "stderr": stderr_text,
        "view_path": str(view_dir),
        "error_msg": error_msg,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Mock runner for Project Schrödinger")
    sub = parser.add_subparsers(dest="subcmd")

    p_exec = sub.add_parser("exec", help="Execute a JSON request")
    p_exec.add_argument("--request", default="-", help="Path to request JSON or '-' for stdin")

    p_clean = sub.add_parser("cleanup", help="Remove a mock session directory")
    p_clean.add_argument("--view", required=True, help="view_path returned by mock exec")

    args = parser.parse_args()
    if args.subcmd == "exec":
        if args.request == "-":
            raw = sys.stdin.read()
        else:
            raw = Path(args.request).read_text(encoding="utf-8")
        req = json.loads(raw)
        result = run_exec(req)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    if args.subcmd == "cleanup":
        view = Path(args.view).resolve()
        parent = view.parent
        if parent.name.startswith("schrodinger-mock-") and parent.exists():
            shutil.rmtree(parent)
            print(json.dumps({"ok": True, "removed": str(parent)}))
            return 0
        print(json.dumps({"ok": False, "error": f"Refusing to remove non-mock path: {view}"}))
        return 1

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
