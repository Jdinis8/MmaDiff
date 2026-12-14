"""Check mirror updates in a disposable Git working tree."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(shutil.which("git"), "Git is required for sync")
class SyncTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-q")
        self.src = self.root / "my notes" / "orbit.nb"
        self.src.parent.mkdir()
        self.src.write_text('Notebook[{Cell["First", "Title"]}]', encoding="utf-8")
        self.git("add", ".")
        self.txt = self.root / "text" / "my notes" / "orbit.txt"

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root)

    def sync(self, success=True):
        result = subprocess.run(
            ["mmadiff", "sync"], cwd=self.root, check=False, capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0 if success else 2, result.stderr)
        return result.stdout if success else result.stderr

    def test_raw_source_is_opt_in(self):
        self.src.write_text('Notebook[{Cell[BoxData[UnknownBox["x"]],"Input"]}]', encoding="utf-8")
        self.sync()
        compact = self.txt.read_text(encoding="utf-8")
        self.assertIn("SHA-256", compact)
        self.assertNotIn("UnknownBox[", compact)
        subprocess.check_output(["mmadiff", "sync", "--raw"], cwd=self.root)
        self.assertIn("UnknownBox[", self.txt.read_text(encoding="utf-8"))
        self.sync()
        self.assertEqual(self.txt.read_text(encoding="utf-8"), compact)

    def test_optional_markdown(self):
        self.sync()
        md = self.root / "markdown" / "my notes" / "orbit.md"
        self.assertFalse(md.exists())
        original = self.txt.read_bytes()
        subprocess.check_output(["mmadiff", "sync", "--markdown"], cwd=self.root)
        self.assertIn("# First", md.read_text(encoding="utf-8"))
        self.assertEqual(original, self.txt.read_bytes())
        md.write_text("handwritten", encoding="utf-8")
        result = subprocess.run(
            ["mmadiff", "sync", "--markdown"], cwd=self.root, check=False, capture_output=True
        )
        self.assertEqual(result.returncode, 2)
        self.assertEqual(md.read_text(), "handwritten")

    def test_mirror(self):
        other = self.root / "orbit.nb"
        other.write_text('Notebook[{Cell["Other", "Title"]}]', encoding="utf-8")
        self.sync()
        copy = self.root / "text" / "orbit.txt"
        self.assertFalse(copy.exists())
        self.assertIn("[Title]\nFirst", self.txt.read_text(encoding="utf-8"))
        self.assertEqual(self.git("ls-files", "text"), b"")
        self.git("add", ".")
        self.sync()
        self.assertIn("[Title]\nOther", copy.read_text(encoding="utf-8"))
        self.assertIn("changed: 0", self.sync())
        self.src.write_text('Notebook[{Cell["Second", "Title"]}]', encoding="utf-8")
        self.sync()
        self.assertIn("[Title]\nSecond", self.txt.read_text(encoding="utf-8"))
        self.git("mv", "my notes/orbit.nb", "renamed.nb")
        self.sync()
        self.assertFalse(self.txt.exists())
        renamed = self.root / "text" / "renamed.txt"
        self.assertTrue(renamed.exists())
        self.git("add", ".")
        self.git("rm", "-f", "renamed.nb")
        self.sync()
        self.assertFalse(renamed.exists())
        self.assertTrue(copy.exists())

    def test_handwritten_text(self):
        self.txt.parent.mkdir(parents=True)
        self.txt.write_text("Keep me", encoding="utf-8")
        self.assertIn("Refusing to overwrite", self.sync(False))
        self.assertEqual(self.txt.read_text(encoding="utf-8"), "Keep me")

    def test_invalid_input_preserves_previous_copy(self):
        self.sync()
        original = self.txt.read_bytes()
        self.src.write_text("Notebook[{", encoding="utf-8")
        self.sync(False)
        self.assertEqual(original, self.txt.read_bytes())

    @unittest.skipIf(os.name == "nt", "Windows symlinks may require additional privileges")
    def test_symlink(self):
        (self.root / "text").symlink_to(self.root, target_is_directory=True)
        self.assertIn("symbolic link", self.sync(False))

    def test_custom_directory_and_exclusions(self):
        other = self.root / "keep.nb"
        other.write_text('Notebook[{Cell["Hi","Title"],Cell[BoxData["7"],"Output"]}]')
        self.git("add", "keep.nb")
        subprocess.run(
            [
                "mmadiff",
                "sync",
                "--output-dir",
                "docs/notes",
                "--exclude",
                "my notes/*",
                "--no-outputs",
            ],
            cwd=self.root,
            check=True,
            capture_output=True,
        )
        root = self.root / "docs" / "notes"
        self.assertFalse((root / "my notes" / "orbit.txt").exists())
        self.assertNotIn("[Output]", (root / "keep.txt").read_text(encoding="utf-8"))
        self.assertFalse(self.txt.exists())
