"""Snapshot checks for the read-only VS Code diff."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PREVIEW = Path(__file__).resolve().parents[1] / "vscode/preview.py"


class EditorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.file = self.root / "eq α.nb"
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.org")
        self.git("config", "commit.gpgsign", "false")
        self.save(1)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root)

    def save(self, n):
        self.file.write_text(
            f'Notebook[{{Cell["{n}","Input"],Cell["result","Output"]}}]', encoding="utf-8"
        )

    def preview(self, mode="working", outputs="false"):
        return json.loads(
            subprocess.check_output(
                [sys.executable, "-I", PREVIEW, mode, outputs, self.file.name], cwd=self.root
            )
        )

    def test_read_only_partial_staging(self):
        self.git("add", ".")
        self.git("commit", "-qm", "start")
        self.save(2)
        self.git("add", ".")
        self.save(3)
        before = self.git("write-tree"), self.file.read_bytes()
        staged = self.preview("staged")
        working = self.preview()
        self.assertEqual(staged["left"], "[Input]\n1\n")
        self.assertEqual(staged["right"], working["left"])
        self.assertEqual(working["left"], "[Input]\n2\n")
        self.assertEqual(working["right"], "[Input]\n3\n")
        self.assertIn("result", self.preview(outputs="true")["right"])
        self.assertEqual(before, (self.git("write-tree"), self.file.read_bytes()))

    def test_unchanged_selection_never_opens_a_different_notebook(self):
        self.git("add", ".")
        self.git("commit", "-qm", "start")
        (self.root / "other.nb").write_bytes(self.file.read_bytes())
        self.git("add", "other.nb")
        self.assertIsNone(self.preview("staged"))
        self.assertIsNone(self.preview())

    def test_new_renamed_and_deleted(self):
        self.assertEqual(self.preview()["left"], "")
        self.git("add", ".")
        self.assertEqual(self.preview("staged")["left"], "")
        self.git("commit", "-qm", "start")
        self.git("mv", self.file.name, "new.nb")
        old = self.file.name
        self.file = self.root / "new.nb"
        self.assertEqual(self.preview("staged")["before"], old)
        self.git("commit", "-qm", "rename")
        self.file.unlink()
        self.assertEqual(self.preview()["right"], "")
        self.git("add", "-u")
        self.assertEqual(self.preview("staged")["right"], "")


class SavedPairTests(unittest.TestCase):
    def test_compare_outside_git(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = [root / "α old.nb", root / "new.nb"]
            for number, path in enumerate(paths):
                path.write_text(
                    f'Notebook[{{Cell["a = {number}", "Input"], Cell["result", "Output"]}}]',
                    encoding="utf-8",
                )
            for outputs in ("true", "false"):
                raw = subprocess.check_output(
                    [sys.executable, "-I", PREVIEW, "compare", outputs, *paths], cwd=root
                )
                result = json.loads(raw)
                self.assertEqual(result["before"], paths[0].name)
                self.assertIn("a = 0", result["left"])
                self.assertIn("a = 1", result["right"])
                self.assertEqual("result" in result["right"], outputs == "true")
            self.assertEqual(set(root.iterdir()), set(paths))
