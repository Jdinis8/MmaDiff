"""Exercise Git's real textconv interface in a disposable repository."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("git"), "Git is required for integration tests")
class GitTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.git("init", "-q")
        self.git("config", "core.autocrlf", "false")
        self.git("config", "diff.mmadiff.textconv", "mmadiff textconv --")
        shutil.copy(ROOT / ".gitattributes", self.repo)
        self.file = self.repo / "a calculation.nb"
        self.source = (ROOT / "tests/notebooks/basics.nb").read_text(encoding="utf-8")
        self.save(self.source)
        self.git("add", "--", self.file.name)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, encoding="utf-8")

    def save(self, source):
        self.file.write_text(source, encoding="utf-8", newline="\n")

    def test_working_tree_and_index(self):
        staged = self.git("diff", "--cached")
        self.assertIn("+[Input]\n+2 + 2", staged)
        self.save(self.source.replace('"2", "+"', '"3", "+"'))
        diff = self.git("diff")
        self.assertIn("-2 + 2\n+3 + 2", diff)
        self.assertNotIn("RowBox", diff)
        self.assertIn("RowBox", self.git("diff", "--no-textconv"))
        self.assertEqual(self.git("show", ":" + self.file.name), self.source)

    def test_metadata_only(self):
        self.save(self.source.replace("In[1]", "In[42]").replace("Open", "Closed"))
        self.assertEqual(self.git("diff"), "")
        self.assertIn("In[42]", self.git("diff", "--no-textconv"))

    def test_output_only(self):
        self.save(self.source.replace('BoxData["4"]', 'BoxData["5"]'))
        self.assertIn("-4\n+5", self.git("diff"))
        self.git("config", "diff.mmadiff.textconv", "mmadiff textconv --no-outputs --")
        self.assertEqual(self.git("diff"), "")

    def test_unknown_boxes_are_visible(self):
        self.save(self.source.replace('BoxData["4"]', 'BoxData[UnknownBox["x"]]'))
        self.assertIn("SHA-256", self.git("diff"))
        self.assertNotIn("BoxData", self.git("diff"))
        self.git("config", "diff.mmadiff.textconv", "mmadiff textconv --raw --")
        self.assertIn('+BoxData[UnknownBox["x"]]', self.git("diff"))

    def test_incomplete_notebook(self):
        self.save("Notebook[{")
        self.assertIn("+Notebook[{", self.git("diff"))

    def review(self, base, head, outputs="true", exclude=""):
        report = self.repo / "notebooks.diff"
        summary = self.repo / "summary.md"
        summary.write_text("", encoding="utf-8")
        env = dict(
            os.environ,
            BASE_SHA=base,
            HEAD_SHA=head,
            RUNNER_TEMP=str(self.repo),
            GITHUB_STEP_SUMMARY=str(summary),
            INCLUDE_OUTPUTS=outputs,
            EXCLUDE=exclude,
        )
        subprocess.run(
            [sys.executable, "-I", ROOT / "scripts/review.py"], cwd=self.repo, env=env, check=True
        )
        return report.read_text(encoding="utf-8"), summary.read_text(encoding="utf-8")

    def test_pull_request(self):
        # Simulate a consumer repository with no local driver or attributes.
        (self.repo / ".gitattributes").unlink()
        self.git("config", "--unset", "diff.mmadiff.textconv")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.org")
        self.git("config", "commit.gpgsign", "false")
        self.git("commit", "-qm", "common ancestor")
        self.save(self.source.replace("first calculation", "base edit"))
        self.git("commit", "-qam", "base only")
        base = self.git("rev-parse", "HEAD").strip()
        self.git("checkout", "-q", "--detach", "HEAD~1")
        self.save(self.source.replace('BoxData["4"]', 'BoxData["5"]'))
        self.git("commit", "-qam", "new result")
        head = self.git("rev-parse", "HEAD").strip()
        report, summary = self.review(base, head)
        self.assertIn("-4\n+5", report)
        self.assertIn(report, summary)
        self.assertNotIn("base edit", report)
        self.assertNotIn("BoxData", report)
        report, summary = self.review(base, head, "false")
        self.assertEqual(report, "")
        self.assertIn("No changes", summary)
        report, _ = self.review(base, head, exclude="a *.nb")
        self.assertEqual(report, "")

        self.save('Notebook[{Cell["' + "```" + "x" * 150000 + '", "Text"]}]')
        self.git("commit", "-qam", "long text")
        report, summary = self.review(base, self.git("rev-parse", "HEAD").strip())
        self.assertIn("````diff", summary)
        self.assertIn("Preview truncated", summary)
        self.assertIn("x" * 150000, report)
        self.assertLess(len(summary), len(report))
