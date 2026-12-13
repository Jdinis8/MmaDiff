import json
import subprocess
import unittest
from pathlib import Path

from mmadiff.notebook import Cell, NotebookError, parse_notebook, read_notebook

EXAMPLES = Path(__file__).parent / "notebooks"


class NotebookTests(unittest.TestCase):
    def test_group_paths_and_saved_output(self):
        cells = read_notebook(EXAMPLES / "basics.nb")
        self.assertEqual([c.style for c in cells], ["Title", "Text", "Input", "Output"])
        self.assertEqual(cells[-1], Cell((3, 2), "Output", 'BoxData["4"]'))

    def test_nested_and_closed_groups(self):
        cells = read_notebook(EXAMPLES / "orbit.nb")
        self.assertEqual(len(cells), 6)
        self.assertIn("Cell[BoxData", cells[2].content)
        self.assertEqual(cells[-1].path, (1, 3, 2))
        self.assertIn("FractionBox", cells[-1].content)

    def test_strings_graphics_and_outline(self):
        cells = read_notebook(EXAMPLES / "graphics.nb")
        self.assertEqual(len(cells), 4)
        self.assertIn(r"\"Cell[ ]\"", cells[1].content)
        self.assertIn("GraphicsBox", cells[-1].content)

    def test_ignores_nested_comments_and_stylesheets(self):
        source = r"""(* outer (* ] *) *)
        Notebook[{Cell["(* ] *)", \
        "Text"], Cell["x", CellTags -> "test"]},
        StyleDefinitions -> Notebook[{Cell["ignored"]}]]"""
        self.assertEqual(
            parse_notebook(source), [Cell((1,), "Text", '"(* ] *)"'), Cell((2,), None, '"x"')]
        )

    def test_empty_document(self):
        self.assertEqual(parse_notebook("Notebook[{}]"), [])

    def test_invalid_documents(self):
        for source in [
            "1 + 1",
            "Notebook[{Cell[]}]",
            'Notebook[{Cell["x"],}]',
            'Notebook[{Cell["unterminated]}]',
            "Notebook[{Cell[BoxData[{1,2]]}]",
            "Notebook[{}] (*",
            "Notebook[{}] extra",
            "Notebook[{Unsupported[]}]",
        ]:
            with self.subTest(source=source), self.assertRaises(NotebookError):
                parse_notebook(source)

    def test_inspect(self):
        cmd = ["mmadiff", "inspect", EXAMPLES / "basics.nb"]
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        self.assertIn("4 cells", result.stdout)
        result = subprocess.run([*cmd, "--json"], check=True, capture_output=True, text=True)
        self.assertEqual(json.loads(result.stdout)[2]["path"], [3, 1])

    def test_cli_error(self):
        result = subprocess.run(
            ["mmadiff", "inspect", __file__], check=False, capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("Expected 'Notebook'", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
