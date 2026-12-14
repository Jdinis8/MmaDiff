"""Check how much of a diff changes for a single edit."""

import json
import unittest

from mmadiff.notebook import Cell, parse_notebook
from mmadiff.render import to_diff, to_markdown


class ReadabilityTests(unittest.TestCase):
    def test_insert_before_unsupported_cells(self):
        group = 'Cell[CellGroupData[{Cell[BoxData[Opaque["a"]],"Output"],Cell["end"]},Open]]'
        src = "Notebook[{" + group + "}]"
        before = parse_notebook(src)
        after = parse_notebook(src.replace("Notebook[{", 'Notebook[{Cell["note","Text"],'))
        for render in (to_markdown, to_diff):
            self.assertEqual(
                render(after), render(after[:1]).rstrip("\n") + "\n\n" + render(before)
            )
            self.assertNotIn("BoxData", render(before))
            self.assertNotEqual(render(before), render(parse_notebook(src.replace('"a"', '"b"'))))
        report = {}
        to_markdown(after, report=report)
        self.assertEqual(report["fallbacks"][0]["path"], "2.1")

    def test_long_sum_one_changed_line(self):
        terms = ["coefficient" + str(i) for i in range(12)]
        row = ',"+",'.join(json.dumps(term) for term in terms)
        source = "BoxData[RowBox[{" + row + "}]]"
        for style in ("Input", "Output"):
            for render in (to_markdown, to_diff):
                before = render([Cell((1,), style, source)]).splitlines()
                edit = source.replace("coefficient7", "changed")
                after = render([Cell((1,), style, edit)]).splitlines()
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
        result = to_markdown([cell])
        self.assertIn(r"{\nabla }_{c}{T}_{1}{}^{a}{}_{B\dagger }\,v{}_{a}", result)
        self.assertNotIn("GridBox", result)
        self.assertIn("CD[-c][T[a,-B†] v[-a]]", to_diff([cell]))
        self.assertIn(meaning, to_diff([cell], raw=True))
        self.assertNotEqual(
            result, to_markdown([Cell((1,), "Output", source.replace("CD[", "PD["))])
        )

    def test_xpert_and_spinor_slots(self):
        grid = r'GridBox[{{"h",StyleBox[GridBox[{{"1"," "},{" ","B\[Dagger]"}}]]}}]'
        meaning = r"h[xAct`xTensor`LI[1], - B\[Dagger]]"
        source = f"BoxData[InterpretationBox[StyleBox[{grid}],{meaning}]]"
        self.assertIn(r"h{}^{1}{}_{B\dagger }", to_markdown([Cell((1,), "Output", source)]))
        mismatch = source.replace("- B", "B")
        self.assertIn("inconsistent tensor index", to_markdown([Cell((1,), "Output", mismatch)]))

    def test_inline_label_retains_enclosing_code(self):
        expression = r'PrintAs[T]="\!\(\*OverscriptBox[\(T\), \(_\)]\)"'
        cell = Cell((1,), "Input", "BoxData[" + json.dumps(expression) + "]")
        for render in (to_markdown, to_diff):
            self.assertIn('PrintAs[T]="OverBar[T]"', render([cell]))
            self.assertIn("OverscriptBox", render([cell], raw=True))

    def test_embedded_box_preserves_surrounding_edit(self):
        source = 'BoxData["f[RowBox[{a,b}]] + z"]'
        cell = Cell((1,), "Input", source)
        for render in (to_markdown, to_diff):
            self.assertIn("] + z", render([cell]))
            self.assertNotIn("RowBox[", render([cell]))
            self.assertNotEqual(
                render([cell]), render([Cell((1,), "Input", source.replace("a,b", "a,c"))])
            )
