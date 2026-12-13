"""Smoke tests for both installed entry points."""

import subprocess
import sys
import unittest
from importlib.metadata import version


class CommandTests(unittest.TestCase):
    def test_version(self):
        for command in (["mmadiff"], [sys.executable, "-m", "mmadiff"]):
            with self.subTest(command=command):
                result = subprocess.run(
                    [*command, "--version"], check=True, capture_output=True, text=True
                )
                self.assertEqual(result.stdout.strip(), f"mmadiff {version('MmaDiff')}")

    def test_no_arguments_shows_help(self):
        result = subprocess.run(["mmadiff"], check=True, capture_output=True, text=True)
        self.assertIn("--version", result.stdout)

    def test_unknown_command_fails(self):
        result = subprocess.run(["mmadiff", "unknown"], check=False, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("unknown", result.stderr)
