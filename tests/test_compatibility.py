"""Lock complete public CLI output against reviewed UTF-8 examples."""

import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).parent


class CompatibilityTests(unittest.TestCase):
    def test_stable_views(self):
        expected = ROOT / "expected"
        sources = sorted((ROOT / "notebooks").glob("*.nb"))
        self.assertTrue(sources)
        with tempfile.TemporaryDirectory() as tmp:
            for path in sources:
                for command, kind in (("convert", "export"), ("textconv", "git")):
                    with self.subTest(notebook=path.name, view=kind):
                        reference = (expected / f"{path.stem}.{kind}.txt").read_text(
                            encoding="utf-8"
                        )
                        data = subprocess.check_output(
                            ["mmadiff", command, str(path.resolve())], cwd=tmp
                        )
                        self.assertEqual(data, reference.encode("utf-8"))

    def test_metadata_and_line_endings(self):
        source = (ROOT / "notebooks" / "basics.nb").read_text(encoding="utf-8")
        changed = source.replace("In[1]:=", "In[900]:=").replace("Open]]", "Closed]]")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "saved.nb"
            path.write_bytes(changed.replace("\n", "\r\n").encode("utf-8-sig"))
            expected = (ROOT / "expected" / "basics.git.txt").read_text(encoding="utf-8")
            self.assertEqual(
                subprocess.check_output(["mmadiff", "textconv", str(path)], cwd=tmp),
                expected.encode(),
            )
