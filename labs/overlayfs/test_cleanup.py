"""Exercise the cleanup failure paths without mounting or running sudo."""

import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import cleanup_lab


class CleanupTests(unittest.TestCase):
    def setUp(self):
        private = tempfile.TemporaryDirectory()
        self.addCleanup(private.cleanup)
        self.home = Path(private.name).resolve()
        home = patch.object(Path, "home", return_value=self.home)
        home.start()
        self.addCleanup(home.stop)
        self.lab = self.home / "overlay-lab.123abc"
        self.lab.mkdir(mode=0o700)
        self.sentinel = self.lab / "keep.txt"
        self.sentinel.write_text("original")
        self.mount = (self.lab / "merged", b"overlay")

    def test_failed_or_uncertain_unmount_preserves_files(self):
        cases = [
            ([[self.mount]], subprocess.CalledProcessError(1, "umount")),
            ([[self.mount], [self.mount]], None),
            ([PermissionError("mountinfo")], None),
            ([[self.mount], ValueError("mountinfo")], None),
            ([[(self.lab / "upper" / "nested", b"tmpfs")]], None),
            ([[(self.lab / "merged", b"ext4")]], None),
        ]
        for snapshots, error in cases:
            with self.subTest(snapshots=snapshots):
                with patch.object(cleanup_lab, "lab_mounts", side_effect=snapshots), \
                     patch.object(subprocess, "run", side_effect=error), \
                     self.assertRaises((RuntimeError, ValueError, OSError, subprocess.CalledProcessError)):
                    cleanup_lab.cleanup(self.lab)
                self.assertEqual(self.sentinel.read_text(), "original")

    def test_unmount_then_remove(self):
        with patch.object(cleanup_lab, "lab_mounts", side_effect=[[self.mount], []]), \
             patch.object(subprocess, "run") as run:
            cleanup_lab.cleanup(self.lab)
        run.assert_called_once_with(["sudo", "umount", "--", str(self.mount[0])], check=True)
        self.assertFalse(self.lab.exists())

    def test_permission_error_limits_sudo_to_named_work_directory(self):
        (self.lab / "work").mkdir()
        with patch.object(cleanup_lab, "lab_mounts", return_value=[]), \
             patch.object(cleanup_lab.shutil, "rmtree", side_effect=PermissionError), \
             patch.object(subprocess, "run", side_effect=subprocess.CalledProcessError(1, "rm")) as run, \
             self.assertRaises(subprocess.CalledProcessError):
            cleanup_lab.cleanup(self.lab)
        run.assert_called_once_with(["sudo", "rm", "-rf", "--one-file-system", "--", "work"],
                                    cwd=self.lab, check=True)
        self.assertTrue(self.sentinel.exists())

    def test_path_guard_rejects_symlinks(self):
        alias = self.home / "overlay-lab.abc123"
        alias.symlink_to(self.lab, target_is_directory=True)
        with self.assertRaises(ValueError):
            cleanup_lab.cleanup(alias)
        self.assertTrue(self.sentinel.exists())

    def test_mountinfo_decodes_paths_and_rejects_empty_input(self):
        rows = (b"1 0 8:1 / / rw - ext4 root rw\n"
                b"2 1 0:2 / /home/a\\040b/overlay-lab.123abc/upper/nested rw - tmpfs tmpfs rw\n")
        lab = Path("/home/a b/overlay-lab.123abc")
        with patch("builtins.open", return_value=io.BytesIO(rows)):
            self.assertEqual(cleanup_lab.lab_mounts(lab), [(lab / "upper/nested", b"tmpfs")])
        with patch("builtins.open", return_value=io.BytesIO()), self.assertRaises(ValueError):
            cleanup_lab.lab_mounts(lab)


if __name__ == "__main__":
    unittest.main()
