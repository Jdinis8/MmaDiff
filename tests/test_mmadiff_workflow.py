"""Exercise the publish step against a local bare remote."""

import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/mmadiff.yml"


@unittest.skipUnless(sys.platform == "linux" and shutil.which("git"), "Linux Actions job")
class PublishTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.remote = self.root / "remote.git"
        self.repo = self.root / "source"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("init", "-q", "--bare", str(self.remote))
        self.git("remote", "add", "origin", str(self.remote))
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.org")
        self.git("config", "commit.gpgsign", "false")
        (self.repo / "README.md").write_text("Unrelated file", encoding="utf-8")
        self.save("Before")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, text=True).strip()

    def remote_git(self, *args):
        return self.git("--git-dir", str(self.remote), *args)

    def save(self, title):
        path = self.repo / "my notes.nb"
        path.write_text(f'Notebook[{{Cell["{title}", "Title"]}}]', encoding="utf-8")
        self.git("add", "README.md", path.name)
        self.git("commit", "-qm", title)
        self.git("push", "-q", "origin", "HEAD")

    def publish(self, success=True, **settings):
        script = textwrap.dedent(WORKFLOW.read_text().split("        run: |\n")[-1])
        env = dict(
            os.environ,
            DEFAULT_BRANCH="main",
            GITHUB_REF_NAME=self.git("branch", "--show-current"),
            GITHUB_SERVER_URL="https://github.com",
            GITHUB_REPOSITORY="example/repo",
            GITHUB_STEP_SUMMARY=str(self.root / "summary"),
            TMPDIR=str(self.root),
            **settings,
        )
        result = subprocess.run(
            ["bash", "-c", script],
            cwd=self.repo,
            env=env,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result.stderr

    def test_shared_preferences_in_workflow(self):
        (self.repo / ".mmadiff.toml").write_text("include_print = false\n", encoding="utf-8")
        (self.repo / "log.nb").write_text(
            'Notebook[{Cell["result","Text"],Cell["diagnostic","Print"]}]', encoding="utf-8"
        )
        self.git("add", "log.nb", ".mmadiff.toml")
        self.save("Hide print cells")
        self.publish()
        self.assertNotIn("diagnostic", self.remote_git("show", "MmaDiff:text/log.txt"))
        (self.repo / ".mmadiff.toml").write_text("include_print = true\n", encoding="utf-8")
        self.git("add", ".mmadiff.toml")
        self.save("Show print cells")
        self.publish()
        self.assertIn("diagnostic", self.remote_git("show", "MmaDiff:text/log.txt"))

    def test_history(self):
        self.publish()
        path = "text/my notes.txt"
        self.assertEqual(self.remote_git("ls-tree", "-r", "--name-only", "MmaDiff"), path)
        self.assertEqual(self.remote_git("rev-list", "--count", "MmaDiff"), "1")
        first = self.remote_git("rev-parse", "MmaDiff")
        self.publish()
        self.assertEqual(self.remote_git("rev-parse", "MmaDiff"), first)
        self.save("After")
        self.publish()
        self.assertEqual(self.remote_git("rev-parse", "MmaDiff^"), first)
        diff = self.remote_git("diff", first, "MmaDiff")
        self.assertIn("-Before\n+After", diff)
        self.assertIn("-Before\n+After", (self.root / "summary").read_text())
        self.assertEqual(self.remote_git("rev-parse", "main"), self.git("rev-parse", "HEAD"))
        self.assertIn(self.remote_git("rev-parse", "MmaDiff"), (self.root / "summary").read_text())
        self.git("checkout", "-qb", "topic/demo")
        self.save("Experiment")
        self.publish()
        self.assertIn("Experiment", self.remote_git("show", "mmadiff/topic/demo:" + path))
        self.assertIn("After", self.remote_git("show", "MmaDiff:" + path))

    def test_markdown_is_additive_and_optional(self):
        self.assertIn('MMADIFF_MARKDOWN: "false"', WORKFLOW.read_text())
        self.publish()
        txt = "text/my notes.txt"
        md = "markdown/my notes.md"
        first = self.remote_git("rev-parse", "MmaDiff")
        self.assertEqual(self.remote_git("show", "MmaDiff:" + txt), "[Title]\nBefore")
        self.publish(MMADIFF_MARKDOWN="true")
        self.assertEqual(self.remote_git("rev-parse", "MmaDiff^"), first)
        self.assertIn("# Before", self.remote_git("show", "MmaDiff:" + md))
        self.assertEqual(self.remote_git("diff", first, "MmaDiff", "--", txt), "")
        self.save("After")
        self.publish(MMADIFF_MARKDOWN="true")
        self.assertIn("# After", self.remote_git("show", "MmaDiff:" + md))
        self.assertIn("After", self.remote_git("show", "MmaDiff:" + txt))
        self.assertNotIn("my notes.md", (self.root / "summary").read_text())
        self.publish(MMADIFF_MARKDOWN="false")
        self.assertEqual(self.remote_git("ls-tree", "-r", "--name-only", "MmaDiff"), txt)
        self.assertIn("MMADIFF_MARKDOWN", self.publish(success=False, MMADIFF_MARKDOWN="typo"))

    def test_remove_last_notebook(self):
        self.publish()
        self.git("rm", "-q", "my notes.nb")
        self.git("commit", "-qm", "Remove notebook")
        self.git("push", "-q", "origin", "HEAD")
        self.publish()
        self.assertEqual(self.remote_git("ls-tree", "-r", "MmaDiff"), "")
        self.assertEqual(self.remote_git("rev-list", "--count", "MmaDiff"), "2")

    def test_output_only_edit_leaves_text_history_unchanged(self):
        for result in ("123", "456"):
            (self.repo / "my notes.nb").write_text(
                f'Notebook[{{Cell["x","Input"],Cell["{result}","Output"]}}]'
            )
            self.git("commit", "-qam", "Update result")
            self.git("push", "-q", "origin", "HEAD")
            self.publish()
        self.assertEqual(self.remote_git("show", "MmaDiff:text/my notes.txt"), "[Input]\nx")
        self.assertEqual(self.remote_git("rev-list", "--count", "MmaDiff"), "1")
        self.publish(MMADIFF_MARKDOWN="true")
        self.assertIn("456", self.remote_git("show", "MmaDiff:markdown/my notes.md"))
        self.assertNotIn("456", self.remote_git("show", "MmaDiff:text/my notes.txt"))

    def test_graphics_diff_without_svg(self):
        example = Path(__file__).parent / "notebooks" / "graphics.nb"
        shutil.copy(example, self.repo / "my notes.nb")
        self.git("commit", "-qam", "Add circle")
        self.git("push", "-q", "origin", "HEAD")
        self.publish(MMADIFF_OUTPUTS="true")
        path = "text/my notes.txt"
        self.assertEqual(self.remote_git("ls-tree", "-r", "--name-only", "MmaDiff"), path)
        before = self.remote_git("show", "MmaDiff:" + path)
        self.assertIn("SHA-256", before)
        self.assertNotIn("CircleBox[", before)
        src = self.repo / "my notes.nb"
        src.write_text(src.read_text().replace("0}, 1]", "0}, 2]"))
        self.git("commit", "-qam", "Change radius")
        self.git("push", "-q", "origin", "HEAD")
        self.publish(MMADIFF_OUTPUTS="true")
        after = self.remote_git("show", "MmaDiff:" + path)
        self.assertNotEqual(before, after)
        self.assertNotIn(".svg", after)

    def test_upgrade_preserves_markdown_history(self):
        self.publish()
        self.remote_git("branch", "-m", "MmaDiff", "markdown")
        previous = self.remote_git("rev-parse", "markdown")
        self.publish()
        self.assertEqual(self.remote_git("rev-parse", "MmaDiff"), previous)
        self.save("Next")
        self.publish()
        self.assertEqual(self.remote_git("rev-parse", "MmaDiff^"), previous)
        self.assertEqual(self.remote_git("rev-parse", "markdown"), previous)

    def test_unrelated_old_branch_is_ignored(self):
        self.git("push", "-q", "origin", "HEAD:refs/heads/markdown")
        self.publish()
        self.assertEqual(self.remote_git("rev-parse", "markdown"), self.git("rev-parse", "HEAD"))
        self.assertEqual(self.remote_git("rev-list", "--count", "MmaDiff"), "1")

    def test_unrelated_destination(self):
        self.git("push", "-q", "origin", "HEAD:refs/heads/MmaDiff")
        self.assertIn("Refusing to replace", self.publish(success=False))
        self.assertEqual(self.remote_git("rev-parse", "MmaDiff"), self.git("rev-parse", "HEAD"))

    def test_incremental_shallow_checkout(self):
        other = self.repo / "other.nb"
        other.write_text('Notebook[{Cell["Other", "Title"]}]', encoding="utf-8")
        self.git("add", "other.nb")
        self.save("First")
        self.publish()
        self.save("Second")
        # Each Actions run starts from a fresh shallow checkout.
        clone = self.root / "shallow"
        self.git("clone", "-q", "--depth=1", "-b", "main", self.remote.as_uri(), str(clone))
        self.repo = clone
        self.publish()
        self.assertIn("Converted 1 · Reused 1", (self.root / "summary").read_text())
        self.assertIn("Other", self.remote_git("show", "MmaDiff:text/other.txt"))
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_options_and_invalid_input(self):
        example = Path(__file__).parent / "notebooks" / "basics.nb"
        shutil.copy(example, self.repo / "other.nb")
        self.git("add", "other.nb")
        self.save("First")
        self.publish()
        self.publish(MMADIFF_OUTPUT_DIR="docs", MMADIFF_EXCLUDE="my *", MMADIFF_OUTPUTS="false")
        self.assertEqual(
            self.remote_git("ls-tree", "-r", "--name-only", "MmaDiff"), "docs/other.txt"
        )
        self.assertNotIn("[Output]", self.remote_git("show", "MmaDiff:docs/other.txt"))
        before = self.remote_git("rev-parse", "MmaDiff")
        self.publish(success=False, MMADIFF_OUTPUT_DIR="../bad")
        (self.repo / "other.nb").write_text("Notebook[", encoding="utf-8")
        self.git("add", "other.nb")
        self.save("Invalid")
        self.assertIn("other.nb", self.publish(success=False))
        self.assertEqual(self.remote_git("rev-parse", "MmaDiff"), before)
