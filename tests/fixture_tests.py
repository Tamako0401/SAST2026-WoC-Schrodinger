#!/usr/bin/env python3
"""Self-check teaching fixtures without needing a contestant implementation."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from acceptance import FIXTURES


class FixtureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="schrodinger-fixtures-")
        self.addCleanup(self.temp.cleanup)
        self.ws = Path(self.temp.name) / "project"
        shutil.copytree(FIXTURES / "sample_project", self.ws)

    def shell(self, fixture, expected=0):
        proc = subprocess.run(["bash", str(FIXTURES / fixture)], cwd=self.ws,
                              text=True, capture_output=True, timeout=5)
        self.assertEqual(proc.returncode, expected, f"{fixture}: {proc.stderr}")
        return proc

    def test_binary_and_empty_directory(self):
        target = self.ws / "assets/sample.bin"
        target.write_bytes(b"\0\xff\x01")
        icon = (self.ws / "assets/icon.txt").read_bytes()
        self.shell("stage2/changes.sh")
        self.assertEqual(target.read_bytes(), b"\0\xff\x02")
        self.assertEqual(target.stat().st_mtime, 1600000000)
        self.assertEqual((self.ws / "assets/icon.txt").read_bytes(), icon)
        self.assertEqual(list((self.ws / "empty").iterdir()), [])

    def test_stage3_modify_delete(self):
        readme = self.ws / "README.md"
        initial = readme.read_bytes()
        self.shell("stage3/solution_a.sh")
        self.assertNotEqual(readme.read_bytes(), initial)
        self.shell("stage3/solution_b.sh")
        self.assertFalse(readme.exists())

    def test_missing_inputs_fail(self):
        self.assertIn("MISSING INPUT: healthcheck.sh", self.shell("stage4/test.sh", 1).stderr)
        shutil.copy2(FIXTURES / "stage4/healthcheck.sh", self.ws)
        (self.ws / "config.json").unlink()
        self.assertIn("MISSING INPUT: config.json", self.shell("stage4/test.sh", 1).stderr)

    def test_port_and_documentation_compose(self):
        shutil.copy2(FIXTURES / "stage4/healthcheck.sh", self.ws)
        self.shell("stage4/test.sh")
        self.shell("stage4/change_port.sh")
        self.shell("stage4/test.sh")
        self.shell("stage4/add_notes.sh")
        self.shell("stage4/test.sh")
        self.assertTrue((self.ws / "deployment.txt").is_file())

    def test_two_valid_edits_disagree_together(self):
        shutil.copy2(FIXTURES / "stage4/healthcheck.sh", self.ws)
        self.shell("stage4/narrow_healthcheck.sh")
        self.shell("stage4/test.sh")
        self.shell("stage4/change_port.sh")
        self.assertIn("SEMANTIC CONFLICT", self.shell("stage4/test.sh", 1).stderr)

    def test_real_candidate_manifest(self):
        tests = json.loads((FIXTURES / "stage5/tests.json").read_text())["tests"]
        for names, expected in [([], 0), (["ready.txt"], 1), (["checked.txt"], 2)]:
            for name in names:
                (self.ws / name).touch()
            codes = [subprocess.run(argv, cwd=self.ws, timeout=3).returncode for argv in tests]
            self.assertEqual(codes.count(0), expected)


if __name__ == "__main__":
    unittest.main()
