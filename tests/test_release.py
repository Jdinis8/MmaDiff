"""Public entry points, tested from an unrelated notebook repository."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from mmadiff.notebook import Cell
from mmadiff.render import to_diff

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

    def test_review_counts_and_focus(self):
        for n in ["2.75", "2.95"]:
            formula = f"energy = kineticEnergy + {n} * potentialEnergy[separation]"
            self.src.write_text(
                'Notebook[{Cell[BoxData["' + formula + '"],"Input"]}]', encoding="utf-8"
            )
            self.commit()
        result = self.call("mmadiff", "diff")
        self.assertIn('Cells: 1 modified\nCell 1: "2.75" → "2.95"', result)
        self.assertIn("-energy = kineticEnergy + 2.75", result)
        self.assertIn("+energy = kineticEnergy + 2.95", result)
        self.assertIn("Cells: 1 added", self.call("mmadiff", "diff", "HEAD~1"))
        self.src.unlink()
        self.commit()
        self.assertIn("Cells: 1 removed", self.call("mmadiff", "diff"))

    def test_revision_range_and_index(self):
        self.save("2", "1")
        self.commit()
        self.save("3", "2")
        self.commit()
        self.save("4", "3")
        self.call("git", "add", ".")
        self.save("5", "4")
        for args, before, after in [
            (("HEAD~1", "HEAD"), 2, 3),
            (("--staged",), 3, 4),
            (("--working",), 4, 5),
        ]:
            with self.subTest(args=args):
                result = self.call("mmadiff", "diff", *args)
                self.assertIn(f"-x^{before}\n+x^{after}", result)
                summary = self.call("mmadiff", "diff", *args, "--stat")
                self.assertEqual(summary.strip(), "equations/a file.nb  1 modified")
        self.call("mmadiff", "diff", "--staged", "HEAD", fail=True)
        self.call("mmadiff", "diff", "--working", "--staged", fail=True)

    def test_filters(self):
        other = self.root / "other.nb"
        for i in [1, 2]:
            self.src.write_text(
                'Notebook[{Cell["Gravity","Section"],Cell["Sub","Subsection"],Cell["orbit'
                + str(i)
                + '","Text"],Cell["Other","Section"],Cell["rest'
                + str(i)
                + '","Text"]}]',
                encoding="utf-8",
            )
            other.write_text(f'Notebook[{{Cell["else{i}","Text"]}}]', encoding="utf-8")
            self.commit()
        path = self.src.relative_to(self.root).as_posix()
        result = self.call("mmadiff", "diff", "--file", path, "--section", "gravity")
        self.assertIn("+orbit2", result)
        self.assertNotIn("rest2", result)
        self.assertNotIn("else2", result)
        self.assertIn("No notebook changes", self.call("mmadiff", "diff", "--section", "absent"))
        self.call("mmadiff", "diff", "--file", "notes.py", fail=True)

    def test_section_and_move_in_review(self):
        for order in ("abcdefghijk", "abdefghijkc"):
            inputs = ",".join(f'Cell[BoxData["{v}"],"Input"]' for v in order)
            self.src.write_text(
                'Notebook[{Cell["Gravity","Section"],' + inputs + "}]", encoding="utf-8"
            )
            self.commit()
        patch = self.call("mmadiff", "diff")
        self.assertIn("@@ [Section] Gravity", patch)
        self.assertIn("Possible move [Input] cell 4 -> 12", patch)
        self.assertIn("-c\n", patch)
        self.assertIn("+c\n", patch)
        self.call("mmadiff", "init")
        self.assertIn("@@ [Section] Gravity", self.call("git", "show", "HEAD"))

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
        legacy = self.root / ".github/workflows/old-sync.yml"
        legacy.parent.mkdir(parents=True)
        legacy.write_bytes((ROOT / ".github/workflows/mmadiff.yml").read_bytes())
        self.assertIn("old-sync.yml", self.call("mmadiff", "init", "--github", fail=True))
        self.assertFalse(legacy.with_name("mmadiff.yml").exists())
        legacy.write_text("name: Other workflow")
        self.call("mmadiff", "init", "--github")
        self.assertEqual(legacy.read_text(), "name: Other workflow")

    def test_text_exports_skip_saved_results(self):
        self.save("2", "1")
        self.commit()
        dest = self.root / "example.txt"
        self.call("mmadiff", "convert", self.src, "-o", dest)
        self.call("mmadiff", "sync")
        synced = self.root / "text/equations/a file.txt"
        preview = self.call("mmadiff", "convert", self.src)
        for text in (preview, dest.read_text(encoding="utf-8"), synced.read_text(encoding="utf-8")):
            self.assertIn("[Input]", text)
            for value in ("[Output]", "9", "message", "log"):
                self.assertNotIn(value, text)
        self.config.write_text("include_outputs = true")
        self.assertIn("[Output]", self.call("mmadiff", "convert", self.src))

    def test_legacy_math_inputs_is_ignored(self):
        self.save("2", "1")
        self.commit()
        expected = self.call("mmadiff", "convert", self.src)
        for value in ("true", "false"):
            with self.subTest(value=value):
                self.config.write_text(f"math_inputs = {value}\n", encoding="utf-8")
                self.assertEqual(self.call("mmadiff", "convert", self.src), expected)
                self.assertIn("x^2", self.call("mmadiff", "diff"))
        self.config.write_text("math_inputs = false\ninclude_outputs = true\n", encoding="utf-8")
        self.call("mmadiff", "sync")
        text = (self.root / "text/equations/a file.txt").read_text(encoding="utf-8")
        self.assertIn("[Output]", text)

    def test_shared_preferences(self):
        self.save("2", "1")
        self.config.write_text(
            "include_messages = false\ninclude_print = false\ninclude_outputs = true\n",
            encoding="utf-8",
        )
        self.commit()
        self.call("mmadiff", "sync")
        txt = (self.root / "text/equations/a file.txt").read_text(encoding="utf-8")
        self.assertIn("x^2", txt)
        for text in [txt, self.call("mmadiff", "diff")]:
            self.assertNotIn("message", text)
            self.assertNotIn("log", text)
            self.assertIn("9", text)
        for invalid in ["include_outputs = 1", "outputs = true", "graphics = 'unknown'", "[bad"]:
            self.config.write_text(invalid, encoding="utf-8")
            self.assertIn(".mmadiff.toml", self.call("mmadiff", "sync", fail=True))


class GeneralNotationTests(unittest.TestCase):
    def test_calculus(self):
        source = r'BoxData[SubsuperscriptBox["\[Integral]","0","\[Infinity]"]]'
        self.assertIn("∫[0 … ∞]", to_diff([Cell((1,), "Output", source)]))
        source = r'BoxData[UnderoverscriptBox["\[Sum]","i","n"]]'
        self.assertIn("∑[i … n]", to_diff([Cell((1,), "Output", source)]))

    def test_symbolic_edit_is_preserved(self):
        original = Cell((1,), "Input", r'BoxData[RowBox[{"\[Alpha]","+","\[Alpha]"}]]')
        changed = Cell((1,), "Input", r'BoxData[RowBox[{"2"," ","\[Alpha]"}]]')
        self.assertIn("α + α", to_diff([original]))
        self.assertIn("2 α", to_diff([changed]))
        self.assertIn(r"\[Alpha]", to_diff([original], raw=True))
