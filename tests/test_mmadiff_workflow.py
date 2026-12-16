"""Exercise the publish step against a local bare remote."""

import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/mmadiff.yml"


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

    def test_standalone_and_action_publish_identically(self):
        embedded = textwrap.dedent(WORKFLOW.read_text().split("        run: |\n")[-1])
        self.assertEqual(embedded, (ROOT / "scripts/sync.sh").read_text())

    def test_action_rejects_unsafe_events_before_install(self):
        defaults = dict(
            os.environ,
            MODE="sync",
            GITHUB_EVENT_NAME="push",
            GITHUB_REF_TYPE="branch",
            GITHUB_REF_NAME="main",
            DEFAULT_BRANCH="main",
            DELETED="false",
            GITHUB_STEP_SUMMARY=str(self.root / "summary"),
            MMADIFF_OUTPUTS="",
            MMADIFF_FINGERPRINTS="",
        )
        for settings, message in [
            ({"MODE": "invalid"}, "mode must"),
            ({"MODE": "review"}, "pull_request"),
            (
                {
                    "MODE": "review",
                    "GITHUB_EVENT_NAME": "pull_request",
                    "BASE_SHA": "",
                    "HEAD_SHA": "",
                },
                "base and head",
            ),
            (
                {
                    "MODE": "review",
                    "GITHUB_EVENT_NAME": "pull_request",
                    "BASE_SHA": "1" * 40,
                    "HEAD_SHA": "2" * 40,
                },
                "fetch-depth: 0",
            ),
            ({"GITHUB_EVENT_NAME": "pull_request"}, "Sync requires"),
            ({"GITHUB_EVENT_NAME": "pull_request_target"}, "Sync requires"),
            ({"GITHUB_REF_TYPE": "tag"}, "live branch"),
            ({"DELETED": "true"}, "live branch"),
            ({"MMADIFF_OUTPUTS": "maybe"}, "true or false"),
        ]:
            with self.subTest(settings=settings):
                result = subprocess.run(
                    ["bash", ROOT / "scripts/action.sh"],
                    cwd=self.repo,
                    env=defaults | settings,
                    check=False,
                    capture_output=True,
                    text=True,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
        for branch in ("MmaDiff", "mmadiff/topic"):
            result = subprocess.check_output(
                ["bash", ROOT / "scripts/action.sh"],
                cwd=self.repo,
                env=defaults | {"GITHUB_REF_NAME": branch},
                text=True,
            )
            self.assertIn("Skipping generated branch", result)
        self.save("Next")
        self.git("checkout", "-q", "--detach", "HEAD~1")
        subprocess.run(
            ["bash", ROOT / "scripts/action.sh"], cwd=self.repo, env=defaults, check=True
        )
        self.assertIn("Skipping stale checkout", (self.root / "summary").read_text())
        self.assertEqual(self.remote_git("branch", "--list", "MmaDiff"), "")

    def publish(self, success=True, **settings):
        script = (ROOT / "scripts/sync.sh").read_text()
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

    def test_section_and_move_in_summary(self):
        for order in ("abcdefghijk", "abdefghijkc"):
            cells = ",".join(f'Cell["{v}","Input"]' for v in order)
            (self.repo / "my notes.nb").write_text(
                'Notebook[{Cell["Gravity","Section"],' + cells + "}]", encoding="utf-8"
            )
            self.git("commit", "-qam", "Change cell order")
            self.git("push", "-q", "origin", "HEAD")
            self.publish()
        summary = (self.root / "summary").read_text(encoding="utf-8")
        self.assertIn("Cells: 1 possibly moved", summary)
        self.assertIn("@@ [Section] Gravity", summary)
        self.assertIn("Possible move [Input] cell 4 -> 12", summary)
        self.assertNotIn("Possible move", self.remote_git("show", "MmaDiff:text/my notes.txt"))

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
        self.assertIn("-[Title] Before\n+[Title] After", diff)
        self.assertIn("-[Title] Before\n+[Title] After", (self.root / "summary").read_text())
        self.assertEqual(self.remote_git("rev-parse", "main"), self.git("rev-parse", "HEAD"))
        self.assertIn(self.remote_git("rev-parse", "MmaDiff"), (self.root / "summary").read_text())
        self.git("checkout", "-qb", "topic/demo")
        self.save("Experiment")
        self.publish()
        self.assertIn("Experiment", self.remote_git("show", "mmadiff/topic/demo:" + path))
        self.assertIn("After", self.remote_git("show", "MmaDiff:" + path))

    def test_upgrade_keeps_history_and_publishes_only_text(self):
        self.git("checkout", "-qb", "MmaDiff")
        self.git("rm", "-q", "my notes.nb")
        self.git("commit", "-qm", "Previous export", "-m", "MmaDiff-Source: main")
        previous = self.git("rev-parse", "HEAD")
        self.git("push", "-q", "origin", "HEAD")
        self.git("checkout", "-q", "main")
        self.publish()
        self.assertEqual(self.remote_git("rev-parse", "MmaDiff^"), previous)
        self.assertEqual(
            self.remote_git("ls-tree", "-r", "--name-only", "MmaDiff"), "text/my notes.txt"
        )
        self.assertEqual(self.remote_git("show", "MmaDiff^:README.md"), "Unrelated file")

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

    def test_opt_in_graphics_fingerprint(self):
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

    def test_delete_only_matching_disposable_mirror(self):
        self.publish()
        self.git("checkout", "-qb", "topic/one")
        self.save("Topic")
        self.publish()

        def deleted(name, kind="branch"):
            env = dict(
                os.environ,
                MODE="sync",
                GITHUB_EVENT_NAME="delete",
                DEFAULT_BRANCH="main",
                DELETED_REF=name,
                DELETED_TYPE=kind,
                GITHUB_ACTION_PATH=str(ROOT),
            )
            subprocess.run(
                ["bash", ROOT / "scripts/action.sh"],
                env=env,
                cwd=self.repo,
                check=True,
                capture_output=True,
            )

        def exists():
            return self.remote_git("branch", "--list", "mmadiff/topic/one")

        deleted("topic/one")
        self.assertTrue(exists())
        self.git("push", "-q", "origin", "--delete", "topic/one")
        deleted("topic/one", "tag")
        self.assertTrue(exists())
        deleted("topic/one")
        self.assertFalse(exists())
        deleted("topic/one")
        deleted("main")
        deleted("MmaDiff")
        self.assertTrue(self.remote_git("branch", "--list", "MmaDiff"))
        self.git("push", "-q", "origin", "HEAD:refs/heads/mmadiff/topic/one")
        deleted("topic/one")
        self.assertTrue(exists())
