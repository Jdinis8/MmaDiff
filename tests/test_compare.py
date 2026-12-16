import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


class CompareTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.old = self.root / "before α.nb"
        self.new = self.root / "after.nb"
        self.source = 'Notebook[{Cell["Gravity","Section"],Cell["x = 1","Input"],Cell["4","Output"],Cell["Other","Section"],Cell["notes","Text"]}]'
        self.old.write_text(self.source, encoding="utf-8")

    def compare(self, source, *flags, success=True):
        self.new.write_text(source, encoding="utf-8")
        result = subprocess.run(
            [shutil.which("mmadiff"), "compare", self.old, self.new, *flags],
            cwd=self.root,
            env=dict(os.environ, PATH=""),
            check=False,
            capture_output=True,
            encoding="utf-8",
        )
        self.assertEqual(result.returncode, 0 if success else 2, result.stderr)
        return result.stdout if success else result.stderr

    def test_standalone(self):
        after = self.source.replace("1", "2").replace("notes", "new")
        self.assertEqual(self.compare(after, "--stat"), "Cells: 2 modified\n")
        patch = self.compare(after, "--section", "gravity")
        self.assertIn("-x = 1\n+x = 2", patch)
        self.assertNotIn("+new", patch)
        self.assertEqual(self.old.read_text(encoding="utf-8"), self.source)
        self.assertEqual(set(self.root.iterdir()), {self.old, self.new})

    def test_outputs_metadata_and_invalid_input(self):
        after = self.source.replace('"4"', '"5"')
        self.assertIn("-4\n+5", self.compare(after))
        self.assertIn("No notebook changes", self.compare(after, "--no-outputs"))
        self.assertIn(
            "No notebook changes",
            self.compare(self.source.replace('"Input"', '"Input", CellID->8')),
        )
        self.assertIn("after.nb", self.compare("Notebook[{", success=False))
