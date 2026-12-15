import os
import subprocess
import tempfile
import unittest
from pathlib import Path

EXAMPLE = Path(__file__).parent / "notebooks" / "graphics.nb"


class GraphicsTests(unittest.TestCase):
    @unittest.skipIf(os.name == "nt", "Creating symlinks may require Windows privileges")
    def test_export_through_directory_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            actual = root / "private" / "var"
            actual.mkdir(parents=True)
            (root / "var").symlink_to(actual, target_is_directory=True)
            out = root / "var" / "folders" / "plot.txt"
            cmd = ["mmadiff", "convert", EXAMPLE, "-o", out]
            subprocess.run(cmd, check=True)
            self.assertTrue((actual / "folders" / "plot.txt").is_file())
            out.unlink()
            out.symlink_to(root / "outside")
            result = subprocess.run(cmd, check=False, capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("symbolic link", result.stderr)
            self.assertFalse((root / "outside").exists())
