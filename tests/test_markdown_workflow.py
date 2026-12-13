"""Exercise the publish step against a local bare remote."""

import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/markdown.yml"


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

    def publish(self, success=True):
        script = textwrap.dedent(WORKFLOW.read_text().split("        run: |\n")[-1])
        env = dict(
            os.environ,
            DEFAULT_BRANCH="main",
            GITHUB_REF_NAME=self.git("branch", "--show-current"),
            GITHUB_SERVER_URL="https://github.com",
            GITHUB_REPOSITORY="example/repo",
            GITHUB_STEP_SUMMARY=str(self.root / "summary"),
            TMPDIR=str(self.root),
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

    def test_history(self):
        self.publish()
        path = "markdown/my notes.md"
        self.assertEqual(self.remote_git("ls-tree", "-r", "--name-only", "markdown"), path)
        self.assertEqual(self.remote_git("rev-list", "--count", "markdown"), "1")
        first = self.remote_git("rev-parse", "markdown")
        self.publish()
        self.assertEqual(self.remote_git("rev-parse", "markdown"), first)
        self.save("After")
        self.publish()
        self.assertEqual(self.remote_git("rev-parse", "markdown^"), first)
        diff = self.remote_git("diff", first, "markdown")
        self.assertIn("-# Before\n+# After", diff)
        self.assertEqual(self.remote_git("rev-parse", "main"), self.git("rev-parse", "HEAD"))
        self.assertIn(self.remote_git("rev-parse", "markdown"), (self.root / "summary").read_text())
        self.git("checkout", "-qb", "topic/demo")
        self.save("Experiment")
        self.publish()
        self.assertIn("Experiment", self.remote_git("show", "mmadiff/topic/demo:" + path))
        self.assertIn("# After", self.remote_git("show", "markdown:" + path))

    def test_remove_last_notebook(self):
        self.publish()
        self.git("rm", "-q", "my notes.nb")
        self.git("commit", "-qm", "Remove notebook")
        self.git("push", "-q", "origin", "HEAD")
        self.publish()
        self.assertEqual(self.remote_git("ls-tree", "-r", "markdown"), "")
        self.assertEqual(self.remote_git("rev-list", "--count", "markdown"), "2")

    def test_unrelated_destination(self):
        self.git("push", "-q", "origin", "HEAD:refs/heads/markdown")
        self.assertIn("Refusing to replace", self.publish(success=False))
        self.assertEqual(self.remote_git("rev-parse", "markdown"), self.git("rev-parse", "HEAD"))
