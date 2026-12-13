"""Coverage for grouping, compatibility and the machine-readable report."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from mmadiff.notebook import Cell, parse_notebook
from mmadiff.render import to_diff, to_markdown


def code(box):
    return to_diff([Cell((1,), "Input", f"BoxData[{box}]")]).split("\n", 1)[1].rstrip()


class ConversionTests(unittest.TestCase):
    def test_precedence(self):
        for source, expected in [
            ('FractionBox["a",RowBox[{"b"," ","c"}]]', "a / (b c)"),
            ('FractionBox[RowBox[{"a","+","b"}],SuperscriptBox["x","2"]]', "(a + b) / x^2"),
            ('SuperscriptBox[FractionBox["a","b"],"2"]', "(a / b)^2"),
            ('SuperscriptBox[SuperscriptBox["x","2"],"3"]', "(x^2)^3"),
            ('RowBox[{"x","-",RowBox[{"y","-","z"}]}]', "x - (y - z)"),
            ('RowBox[{"-","x","+","y"}]', "-x + y"),
            ('RowBox[{"x","=","y",";"}]', "x = y;"),
        ]:
            with self.subTest(source=source):
                self.assertEqual(code(source), expected)

    def test_multiline(self):
        source = r'RowBox[{"f","[","\[IndentingNewLine]","a",",","b","]"}]'
        self.assertEqual(code(source), "f[\n  a, b]")

    def test_legacy(self):
        cells = parse_notebook(r'Notebook[{Cell[BoxData[\(a + b\)], "Input"]}]')
        self.assertIn("a + b", to_markdown(cells))
        self.assertNotIn("raw source", to_markdown(cells))

    def test_matrix(self):
        grid = 'GridBox[{{"1","2"},{"3",FractionBox["1","2"]}}]'
        cell = Cell((1,), "Output", f"BoxData[TagBox[{grid}, MatrixForm]]")
        self.assertIn(r"\begin{matrix}1 & 2 \\ 3 & \frac{1}{2}\end{matrix}", to_markdown([cell]))
        self.assertEqual(code(grid), "{{1, 2}, {3, 1 / 2}}")

    def test_message(self):
        body = 'TemplateBox[{"Foo","bad","Missing value",2,4},"MessageTemplate2"]'
        self.assertEqual(code(body), "Foo::bad: Missing value")

    def test_report_is_separate_and_preserves_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.nb"
            source = 'BoxData[Unknown["value"]]'
            path.write_text(
                f'Notebook[{{Cell["Hello","Text"],Cell[{source},"Input"],Cell["4","Output"]}}]',
                encoding="utf-8",
            )
            result = subprocess.run(
                ["mmadiff", "convert", path, "--report", "--no-outputs"],
                check=True,
                capture_output=True,
                text=True,
            )
            report = json.loads(result.stderr)
            self.assertNotIn(source, result.stdout)
            self.assertIn("SHA-256", result.stdout)
            raw = subprocess.check_output(["mmadiff", "convert", path, "--raw"], text=True)
            self.assertIn(source, raw)
            self.assertEqual(report["total"], 3)
            self.assertEqual(report["omitted"], 1)
            self.assertEqual(report["rendered"], 1)
            self.assertEqual(report["fallbacks"][0]["path"], "2")

    def test_bad_grid_and_dynamic_output(self):
        for body in ('GridBox[{{"a"},{"b","c"}}]', 'DynamicModuleBox[{}, "value"]'):
            source = f"BoxData[{body}]"
            result = to_markdown([Cell((1,), "Output", source)])
            self.assertIn("SHA-256", result)
            self.assertNotIn(source, result)
            self.assertIn(source, to_markdown([Cell((1,), "Output", source)], raw=True))
