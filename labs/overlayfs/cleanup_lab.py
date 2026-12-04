"""Unmount this lab's OverlayFS views before removing its private workspace."""

import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys


def lab_mounts(lab):
    """Read the current mount namespace, including bind mounts and nested mounts."""
    mounts = []
    saw_root = False
    with open("/proc/self/mountinfo", "rb") as stream:
        for row in stream:
            left, right = row.split(b" - ", 1)
            target = re.sub(rb"\\([0-7]{3})", lambda m: bytes([int(m[1], 8)]),
                            left.split()[4])
            path = Path(os.fsdecode(target))
            if path == Path("/"):
                saw_root = True
            if path == lab or lab in path.parents:
                mounts.append((path, right.split()[0]))
    if not saw_root:
        raise ValueError("incomplete /proc/self/mountinfo")
    return mounts


def cleanup(lab):
    home = Path.home().resolve()
    if lab.parent != home or not re.fullmatch(r"overlay-lab\.[A-Za-z0-9]{6}", lab.name):
        raise ValueError(f"unexpected workspace path: {lab}")
    info = lab.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid()
            or info.st_mode & 0o077):
        raise ValueError(f"expected a private directory owned by the current user: {lab}")

    views = {lab / "merged", lab / "merged-b"}
    mounts = lab_mounts(lab)
    for path, fs_type in mounts:
        if path not in views or fs_type != b"overlay":
            raise RuntimeError(f"unexpected mount at {path}")
    for path, _ in mounts:
        subprocess.run(["sudo", "umount", "--", str(path)], check=True)
    if lab_mounts(lab):
        raise RuntimeError("mounts are still present in the workspace")

    # An OverlayFS work directory can contain kernel-owned, mode-000 entries.
    # Elevate only after an access error and only for these two fixed names.
    for name in ("work", "work-b"):
        scratch = lab / name
        if scratch.exists() and not scratch.is_symlink():
            try:
                shutil.rmtree(scratch)
            except PermissionError:
                subprocess.run(["sudo", "rm", "-rf", "--one-file-system", "--", name],
                               cwd=lab, check=True)
    shutil.rmtree(lab)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 cleanup_lab.py ABSOLUTE_LAB_DIRECTORY")
    try:
        cleanup(Path(sys.argv[1]))
    except (OSError, ValueError, IndexError, RuntimeError, subprocess.CalledProcessError) as err:
        sys.exit(f"[overlayfs-lab] Cleanup stopped: {err}\nInspect workspace: {sys.argv[1]}")
