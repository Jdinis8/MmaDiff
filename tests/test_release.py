"""Public entry points, tested from an unrelated notebook repository."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from mmadiff.notebook import Cell
from mmadiff.render import to_diff, to_markdown

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("git"), "Git is required")
class ReleaseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "my work"
        self.root.mkdir()
        self.call("git", "init", "-q")
        for name, value in (
            ("user.name", "Test"),
            ("user.email", "test@example.org"),
            ("commit.gpgsign", "false"),
            ("core.autocrlf", "false"),
        ):
            self.call("git", "config", name, value)
        self.src = self.root / "equations" / "a file.nb"
        self.src.parent.mkdir()
        self.config = self.root / ".mmadiff.toml"

    def call(self, *args, fail=False):
        result = subprocess.run(
            args, cwd=self.root, check=False, capture_output=True, encoding="utf-8"
        )
        if fail:
            self.assertNotEqual(result.returncode, 0)
            return result.stderr
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def save(self, power, stamp):
        self.src.write_text(
            'Notebook[{Cell[BoxData[SuperscriptBox["x","'
            + power
            + '"]],"Input",CellID->'
            + stamp
            + '],Cell["message","Message"],Cell["log","Print"],Cell["9","Output"]}]',
            encoding="utf-8",
        )

    def commit(self):
        self.call("git", "add", ".")
        self.call("git", "commit", "-qm", "example")

    def test_review_commit_without_setup(self):
        self.save("2", "1")
        self.commit()
        self.assertIn("+x^2", self.call("mmadiff", "diff"))
        self.save("3", "2")
        self.commit()
        self.save("4", "3")
        result = self.call("mmadiff", "diff")
        self.assertIn("-x^2\n+x^3", result)
        self.assertNotIn("x^4", result)
        self.assertNotIn("BoxData", result)
        self.assertNotIn("[Output]", self.call("mmadiff", "diff", "HEAD~1", "--no-outputs"))
        self.assertNotIn("diff.mmadiff", self.call("git", "config", "--local", "--list"))
        self.assertFalse((self.root / ".git/info/attributes").exists())
        self.call("mmadiff", "diff", "unknown-revision", fail=True)
        self.save("3", "4")
        self.commit()
        self.assertIn("No notebook changes", self.call("mmadiff", "diff"))

    def test_init_is_local_and_repeatable(self):
        self.save("2", "1")
        self.commit()
        attrs = self.root / ".git/info/attributes"
        attrs.write_bytes(b"*.md text")
        self.call("mmadiff", "init")
        self.call("mmadiff", "init")
        self.assertEqual(attrs.read_text(), "*.md text\n*.nb diff=mmadiff\n")
        self.assertFalse(self.call("git", "status", "--porcelain"))
        self.save("3", "2")
        self.assertIn("-x^2\n+x^3", self.call("git", "diff"))
        self.call("git", "config", "diff.mmadiff.textconv", "custom-command")
        self.call("mmadiff", "init", fail=True)
        self.assertEqual(
            self.call("git", "config", "diff.mmadiff.textconv").strip(), "custom-command"
        )

    def test_init_respects_other_drivers(self):
        (self.root / ".gitattributes").write_text("*.nb diff=other\n", encoding="utf-8")
        self.call("mmadiff", "init", fail=True)
        self.assertNotIn("diff.mmadiff", self.call("git", "config", "--local", "--list"))

    def test_workflow_installation(self):
        name = ".github/workflows/mmadiff.yml"
        for _ in range(2):
            self.assertIn(name, self.call("mmadiff", "init", "--github"))
        self.assertIn(f'"{name}"', (ROOT / name).read_text(encoding="utf-8"))
        dest = self.root / name
        self.assertEqual(
            dest.read_text(encoding="utf-8"), (ROOT / name).read_text(encoding="utf-8")
        )
        self.assertFalse(self.call("git", "ls-files"))
        dest.write_text("custom", encoding="utf-8")
        self.call("mmadiff", "init", "--github", fail=True)
        self.assertEqual(dest.read_text(), "custom")

    def test_workflow_upgrade_avoids_duplicate_publishers(self):
        legacy = self.root / ".github/workflows/markdown.yml"
        legacy.parent.mkdir(parents=True)
        legacy.write_bytes((ROOT / ".github/workflows/mmadiff.yml").read_bytes())
        self.assertIn("markdown.yml", self.call("mmadiff", "init", "--github", fail=True))
        self.assertFalse(legacy.with_name("mmadiff.yml").exists())
        legacy.write_text("name: Check Markdown")
        self.call("mmadiff", "init", "--github")
        self.assertEqual(legacy.read_text(), "name: Check Markdown")

    def test_text_exports_skip_saved_results(self):
        self.save("2", "1")
        self.commit()
        dest = self.root / "example.txt"
        self.call("mmadiff", "convert", self.src, "-o", dest)
        self.call("mmadiff", "sync", "--markdown")
        synced = self.root / "text/equations/a file.txt"
        preview = self.call("mmadiff", "convert", self.src)
        for text in (preview, dest.read_text(encoding="utf-8"), synced.read_text(encoding="utf-8")):
            self.assertIn("[Input]", text)
            for value in ("[Output]", "9", "message", "log"):
                self.assertNotIn(value, text)
        self.config.write_text("include_outputs = true")
        self.assertIn("[Output]", self.call("mmadiff", "convert", self.src))

    def test_shared_preferences(self):
        self.save("2", "1")
        self.config.write_text(
            "include_messages = false\ninclude_print = false\nmath_inputs = true\n",
            encoding="utf-8",
        )
        self.commit()
        self.call("mmadiff", "sync", "--markdown")
        md = (self.root / "markdown/equations/a file.md").read_text(encoding="utf-8")
        self.assertIn("{x}^{2}", md)
        for text in [md, self.call("mmadiff", "diff")]:
            self.assertNotIn("message", text)
            self.assertNotIn("log", text)
            self.assertIn("9", text)
        for invalid in ["include_outputs = 1", "outputs = true", "graphics = 'unknown'", "[bad"]:
            self.config.write_text(invalid, encoding="utf-8")
            self.assertIn(".mmadiff.toml", self.call("mmadiff", "sync", fail=True))


class GeneralNotationTests(unittest.TestCase):
    def test_calculus(self):
        source = r'BoxData[SubsuperscriptBox["\[Integral]","0","\[Infinity]"]]'
        self.assertIn(r"\int_{0}^{\infty }", to_markdown([Cell((1,), "Output", source)]))
        source = r'BoxData[UnderoverscriptBox["\[Sum]","i","n"]]'
        self.assertIn(r"\sum_{i}^{n}", to_markdown([Cell((1,), "Output", source)]))

    def test_symbolic_edit_is_preserved(self):
        original = Cell((1,), "Input", r'BoxData[RowBox[{"\[Alpha]","+","\[Alpha]"}]]')
        changed = Cell((1,), "Input", r'BoxData[RowBox[{"2"," ","\[Alpha]"}]]')
        self.assertIn("α + α", to_diff([original]))
        self.assertIn("2 α", to_diff([changed]))
        self.assertIn(r"\[Alpha]", to_diff([original], raw=True))
