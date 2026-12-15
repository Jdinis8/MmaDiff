"""Coverage for grouping, compatibility and the machine-readable report."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from mmadiff.notebook import Cell, parse_notebook
from mmadiff.render import to_diff


def code(box):
    return to_diff([Cell((1,), "Input", f"BoxData[{box}]")]).split("\n", 1)[1].rstrip()


class ConversionTests(unittest.TestCase):
    def test_precedence(self):
        for source, expected in [
            ('FractionBox["a",RowBox[{"b"," ","c"}]]', "a/(b c)"),
            ('FractionBox[RowBox[{"a","+","b"}],SuperscriptBox["x","2"]]', "(a + b)/x^2"),
            ('SuperscriptBox[FractionBox["a","b"],"2"]', "(a/b)^2"),
            ('SuperscriptBox[SuperscriptBox["x","2"],"3"]', "(x^2)^3"),
            ('RowBox[{"x","-",RowBox[{"y","-","z"}]}]', "x - (y - z)"),
            ('RowBox[{"-","x","+","y"}]', "-x + y"),
            ('RowBox[{"x","=","y",";"}]', "x = y;"),
        ]:
            with self.subTest(source=source):
                self.assertEqual(code(source), expected)

    def test_named_operators(self):
        for name, symbol in {
            "CenterDot": "·",
            "Cross": "×",
            "Times": "*",
            "CircleTimes": "⊗",
            "CirclePlus": "⊕",
            "Proportional": "∝",
            "TildeEqual": "≃",
            "Congruent": "≡",
            "Rule": "->",
            "RuleDelayed": ":>",
        }.items():
            with self.subTest(name=name):
                row = r'RowBox[{"a","\[' + name + ']","b"}]'
                self.assertEqual(code(row), f"a {symbol} b")
        for name in ("InvisibleTimes", "InvisibleSpace", "VeryThinSpace"):
            row = r'RowBox[{"a","\[' + name + ']","b"}]'
            self.assertEqual(code(row), "a b")
            self.assertEqual(code(f'FractionBox["x",{row}]'), "x/(a b)")

    def test_simple_scripts_and_grouping(self):
        for source, expected in [
            ('SubscriptBox["x","12"]', "x₁₂"),
            ('SubscriptBox["S","eff"]', "S_eff"),
            (r'SubscriptBox["\[PartialD]","\[Mu]"]', "∂_μ"),
            ('SuperscriptBox[SubscriptBox["x","1"],"2"]', "x₁^2"),
            ('OverscriptBox["n","^"]', "n̂"),
            ('OverscriptBox["xy","^"]', "Overscript[xy, ^]"),
            (r'RowBox[{OverscriptBox["n","^"],"\[Congruent]","v"}]', "n̂ ≡ v"),
            ('OverscriptBox["x","."]', "ẋ"),
            (r'OverscriptBox["x","\[DoubleDot]"]', "ẍ"),
            (r'SuperscriptBox["f","\[DoublePrime]"]', "f″"),
            (r'SuperscriptBox[RowBox[{"a","+","b"}],"\[Prime]"]', "(a + b)′"),
            ('SubscriptBox["x",RowBox[{"i","+","1"}]]', "Subscript[x, i + 1]"),
            ('OverscriptBox["xy","."]', "Overscript[xy, .]"),
            ('SubscriptBox[SubscriptBox["x","1"],"2"]', "Subscript[x₁, 2]"),
        ]:
            with self.subTest(source=source):
                self.assertEqual(code(source), expected)

    def test_multiline(self):
        source = r'RowBox[{"f","[","\[IndentingNewLine]","a",",","b","]"}]'
        self.assertEqual(code(source), "f[\n  a, b]")

    def test_legacy(self):
        cells = parse_notebook(r'Notebook[{Cell[BoxData[\(a + b\)], "Input"]}]')
        self.assertIn("a + b", to_diff(cells))
        self.assertNotIn("raw source", to_diff(cells))

    def test_matrix(self):
        grid = 'GridBox[{{"1","2"},{"3",FractionBox["1","2"]}}]'
        cell = Cell((1,), "Output", f"BoxData[TagBox[{grid}, MatrixForm]]")
        self.assertIn("{{1, 2}, {3, 1/2}}", to_diff([cell]))
        self.assertEqual(code(grid), "{{1, 2}, {3, 1/2}}")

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
            result = to_diff([Cell((1,), "Output", source)])
            self.assertIn("SHA-256", result)
            self.assertNotIn(source, result)
            self.assertIn(source, to_diff([Cell((1,), "Output", source)], raw=True))

    def test_fraction_grouping(self):
        self.assertEqual(
            code('FractionBox[RowBox[{"a","+","b"}],RowBox[{"c","+","d"}]]'), "(a + b)/(c + d)"
        )
        self.assertEqual(code('FractionBox[FractionBox["a","b"],"c"]'), "(a/b)/c")
        self.assertEqual(code('FractionBox["a",FractionBox["b","c"]]'), "a/(b/c)")

    def test_precision_is_visible(self):
        self.assertEqual(code('"1.25`*^-9"'), "1.25*^-9")
        for literal in ("1.25`20", "1.25``4", "1`", "0.1234567891234567`", '"1.25`"'):
            self.assertEqual(code(json.dumps(literal)), literal)
        self.assertIn("1.25`", to_diff([Cell((1,), "Input", 'BoxData["1.25`"]')], raw=True))

        self.assertIn("1.25`", to_diff([Cell((1,), "Text", '"1.25`"')]))

    def test_comments_and_literals(self):
        self.assertEqual(code('RowBox[{"a","(*","note","*)","b"}]'), "a (* note *) b")
        self.assertEqual(code('RowBox[{"(*","a","(*","b","*)","c","*)"}]'), "(* a(*b*)c *)")
        self.assertEqual(code('RowBox[{"(*","x","-","y","*)"}]'), "(* x-y *)")
        self.assertEqual(code(json.dumps('"(*literal*)"')), '"(*literal*)"')

    def test_named_math_characters(self):
        self.assertEqual(code(r'RowBox[{"\[Phi]","\[Equal]","\[CurlyPhi]"}]'), "ϕ == φ")
        self.assertEqual(code(r'"\[GothicCapitalD]\[LeoSign]\[CurlyTheta]"'), "𝔇♌ϑ")


class FormulaTests(unittest.TestCase):
    def test_nested_fractions(self):
        self.assertEqual(
            code('FractionBox[FractionBox["a","b"],FractionBox["c","d"]]'), "(a/b) / (c/d)"
        )
        self.assertEqual(code('FractionBox["a",FractionBox["b","c"]]'), "a/(b/c)")
        self.assertEqual(code('FractionBox[SqrtBox["a"],"b"]'), "Sqrt[a]/b")
        self.assertEqual(code('SuperscriptBox[FractionBox["a","b"],"3"]'), "(a/b)^3")

    def test_grids(self):
        self.assertEqual(code('GridBox[{{"1"},{"2"},{"3"}}]'), "{\n  {1},\n  {2},\n  {3}\n}")
        cases = r'RowBox[{"\[Piecewise]",GridBox[{{"x","x > 0"},{"0","True"}}]}]'
        self.assertEqual(code(cases), "Piecewise[\n  x if x > 0,\n  0 if True\n]")

    def test_higher_derivatives(self):
        self.assertEqual(code('SuperscriptBox["f","′′′′"]'), "f⁽⁴⁾")
        self.assertEqual(code(r'SubscriptBox["\[PartialD]",RowBox[{"x",",","y"}]]'), "∂_{x, y}")
