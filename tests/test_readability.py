"""Check how much of a diff changes for a single edit."""

import json
import unittest

from mmadiff.notebook import Cell, parse_notebook
from mmadiff.render import to_diff


class ReadabilityTests(unittest.TestCase):
    def test_named_punctuation_and_accents(self):
        source = (
            r'Notebook[{Cell[TextData[{"\[OpenCurlyDoubleQuote]Jo\[ATilde]o\[CloseCurlyQuote]s ",'
            r'"\[OpenCurlyQuote]a\[CCedilla]\[ATilde]o\[CloseCurlyQuote]\[CloseCurlyDoubleQuote]",'
            r'" \[LongDash] \[CapitalAAcute]lvares 1\[Dash]2\[Ellipsis]"}],"Text"]}]'
        )
        cells = parse_notebook(source)
        self.assertEqual(to_diff(cells), "[Text]\n“João’s ‘ação’” — Álvares 1–2…\n")
        self.assertIn(r"\[CloseCurlyQuote]", to_diff(cells, raw=True))

    def test_styled_alphabets_and_raw_view(self):
        source = (
            r'"\[ScriptCapitalH] \[ScriptCapitalL] \[DoubleStruckCapitalR] '
            r'\[DoubleStruckCapitalC] \[ScriptA] \[DoubleStruckZ] \[UnknownSymbol]"'
        )
        cells = [Cell((1,), "Text", source)]
        self.assertEqual(to_diff(cells), "[Text]\nℋ ℒ ℝ ℂ 𝒶 𝕫 \\[UnknownSymbol]\n")
        self.assertEqual(to_diff(cells, raw=True), f"[Text]\n{source[1:-1]}\n")
        box = r'BoxData[RowBox[{SubscriptBox["x","2"],"\[Rule]","\[Alpha]"}]]'
        cells = [Cell((1,), "Input", box)]
        self.assertIn("x₂ -> α", to_diff(cells))
        self.assertIn(r"Subscript[x, 2]\[Rule]\[Alpha]", to_diff(cells, raw=True))

    def test_insert_before_unsupported_cells(self):
        group = 'Cell[CellGroupData[{Cell[BoxData[Opaque["a"]],"Output"],Cell["end"]},Open]]'
        src = "Notebook[{" + group + "}]"
        before = parse_notebook(src)
        after = parse_notebook(src.replace("Notebook[{", 'Notebook[{Cell["note","Text"],'))
        self.assertEqual(to_diff(after), to_diff(after[:1]).rstrip("\n") + "\n\n" + to_diff(before))
        self.assertNotIn("BoxData", to_diff(before))
        self.assertNotEqual(to_diff(before), to_diff(parse_notebook(src.replace('"a"', '"b"'))))
        report = {}
        to_diff(after, report=report)
        self.assertEqual(report["fallbacks"][0]["path"], "2.1")

    def test_long_sum_one_changed_line(self):
        terms = ["coefficient" + str(i) for i in range(12)]
        row = ',"+",'.join(json.dumps(term) for term in terms)
        source = "BoxData[RowBox[{" + row + "}]]"
        for style in ("Input", "Output"):
            before = to_diff([Cell((1,), style, source)]).splitlines()
            edit = source.replace("coefficient7", "changed")
            after = to_diff([Cell((1,), style, edit)]).splitlines()
            self.assertGreaterEqual(len(before), len(terms))
            self.assertEqual(len(before), len(after))
            changed = [a for a, b in zip(before, after, strict=True) if a != b]
            self.assertEqual(len(changed), 1)
            self.assertIn("coefficient7", changed[0])

    def test_long_literal_is_not_split(self):
        literal = '"a + b, c - d; " ' * 30
        source = 'BoxData[RowBox[{"x","=",' + json.dumps(literal) + "}]]"
        self.assertIn(literal, to_diff([Cell((1,), "Input", source)]))

    def test_spinor_contraction_and_derivative(self):
        tensor = (
            r'GridBox[{{SubscriptBox["T","1"],StyleBox[GridBox[{{"a"," "},{" ","B\[Dagger]"}}]]}}]'
        )
        vector = r'GridBox[{{"v",StyleBox[GridBox[{{" "},{"a"}}]]}}]'
        display = r'RowBox[{SubscriptBox["\[Del]","c"],' + tensor + '," ",' + vector + "}]"
        meaning = r"CD[-c][T[a,-B\[Dagger]] v[-a]]"
        source = f"BoxData[InterpretationBox[StyleBox[{display}],{meaning}]]"
        cell = Cell((1,), "Output", source)
        result = to_diff([cell])
        self.assertNotIn("GridBox", result)
        self.assertIn("CD[-c][T[a,-B†] v[-a]]", to_diff([cell]))
        self.assertIn(meaning, to_diff([cell], raw=True))
        self.assertNotEqual(result, to_diff([Cell((1,), "Output", source.replace("CD[", "PD["))]))

    def test_xpert_and_spinor_slots(self):
        grid = r'GridBox[{{"h",StyleBox[GridBox[{{"1"," "},{" ","B\[Dagger]"}}]]}}]'
        meaning = r"h[xAct`xTensor`LI[1], - B\[Dagger]]"
        source = f"BoxData[InterpretationBox[StyleBox[{grid}],{meaning}]]"
        result = to_diff([Cell((1,), "Output", source)])
        self.assertIn("h[xAct`xTensor`LI[1], - B†]", result)
        changed = source.replace("- B", "B")
        self.assertNotEqual(result, to_diff([Cell((1,), "Output", changed)]))

    def test_inline_label_retains_enclosing_code(self):
        expression = r'PrintAs[T]="\!\(\*OverscriptBox[\(T\), \(_\)]\)"'
        cell = Cell((1,), "Input", "BoxData[" + json.dumps(expression) + "]")
        self.assertIn('PrintAs[T]="OverBar[T]"', to_diff([cell]))
        self.assertIn("OverscriptBox", to_diff([cell], raw=True))

    def test_embedded_box_preserves_surrounding_edit(self):
        source = 'BoxData["f[RowBox[{a,b}]] + z"]'
        cell = Cell((1,), "Input", source)
        self.assertIn("] + z", to_diff([cell]))
        self.assertNotIn("RowBox[", to_diff([cell]))
        self.assertNotEqual(
            to_diff([cell]), to_diff([Cell((1,), "Input", source.replace("a,b", "a,c"))])
        )
