"""Readability and failure isolation for saved notebook expressions."""

import json
import unittest

from mmadiff.notebook import Cell, parse_notebook
from mmadiff.render import to_diff
from mmadiff.sync import render_file


def render(box, **options):
    cell = Cell((1,), "Input", f"BoxData[{box}]")
    return render_file([cell], **options).removeprefix("[Input]\n").removesuffix("\n")


class ExpressionTests(unittest.TestCase):
    def test_legacy_lines(self):
        src = (
            r'Notebook[{Cell[BoxData[{\(\(a = Cycles[{1, 2}];\)\), "\n", '
            r'\(\(b = "x";\)\), "\[IndentingNewLine]", \(f[a,b]\)}],"Input"]}]'
        )
        self.assertEqual(
            render_file(parse_notebook(src)), '[Input]\na = Cycles[{1, 2}];\nb = "x";\nf[a,b]\n'
        )

    def test_display_and_stored_meaning(self):
        self.assertEqual(render('InterpretationBox["M",Mass,Editable -> False]'), "Mass")
        self.assertEqual(render('InterpretationBox["M",mass,Editable -> False]'), "mass")
        self.assertEqual(render(r'InterpretationBox["\[Infinity]",DirectedInfinity[1]]'), "∞")
        self.assertEqual(
            render('InterpretationBox[RowBox[{"f","[","x","]"}],f[x],Editable->False]'), "f[x]"
        )
        self.assertEqual(render('TagBox[StyleBox["x",Bold],FullForm]'), "x")

    def test_box_source_in_quoted_string(self):
        expression = r'PrintAsSmaller[p_] := "\*StyleBox[\""<>PrintAs[p]<>"\",FontSize->Tiny]"'
        self.assertEqual(render(json.dumps(expression)), expression)

    def test_saved_message_with_quoted_boxes(self):
        source = json.dumps('Uncaught "RowBox[{x,y}]" here')
        message = Cell((1,), "Message", f"BoxData[{source}]")
        text = to_diff([message])
        self.assertIn("Uncaught", text)
        self.assertNotIn("RowBox[", text)

    def test_multiple_nested_fallbacks(self):
        box = r'RowBox[{"x","+",UnknownBox["a,]",y[1,2]],"+",TagBox["b",Unknown],"+","z"}]'
        report = {}
        text = render(box, report=report)
        self.assertTrue(text.startswith("x + ⟨Unknown · SHA-256 "))
        self.assertTrue(text.endswith("⟩ + z"))
        self.assertEqual(report["fallbacks"], [])
        self.assertEqual(report["partials"][0]["path"], "1")
        first, second = report["partials"][0]["boxes"]
        self.assertIn(first["digest"], text)
        self.assertIn(second["digest"], text)
        edited = render(box.replace("y[1,2]", "y[1,3]"))
        self.assertNotIn(first["digest"], edited)
        self.assertIn(second["digest"], edited)
        self.assertIn(box, render(box, raw=True))

    def test_nested_fallback_inside_fraction(self):
        text = render('FractionBox[OpaqueBox["u"],RowBox[{"a","+","b"}]]')
        self.assertIn("SHA-256", text)
        self.assertTrue(text.endswith("/(a + b)"))

    def test_graphic_in_row_keeps_siblings(self):
        cell = Cell((1,), "Output", 'BoxData[RowBox[{"plot",":",GraphicsBox[{}]}]]')
        text = to_diff([cell])
        self.assertIn("plot:", text)
        self.assertIn("SHA-256", text)

    def test_derivatives(self):
        for source, expected in [
            ('"Derivative[2][f][x]"', "f″[x]"),
            ('RowBox[{"Derivative","[","1","]","[","f","]","[","x","]"}]', "f′[x]"),
            (r'SuperscriptBox["f","\[TriplePrime]"]', "f‴"),
            ('"Derivative[4][g][x]"', "g⁽⁴⁾[x]"),
            ('"Derivative[1,0][f][x,y]"', "f⁽¹,⁰⁾[x,y]"),
            ('"Derivative[n][f][x]"', "Derivative[n][f][x]"),
            ('"myDerivative[2][f][x]"', "myDerivative[2][f][x]"),
            ('"(* Derivative[2][f][x] *)"', "(* Derivative[2][f][x] *)"),
        ]:
            with self.subTest(source=source):
                self.assertEqual(render(source), expected)
        self.assertEqual(render('"Derivative[2][f][x]"', raw=True), "Derivative[2][f][x]")
        self.assertEqual(render(json.dumps('"Derivative[2][f]"')), '"Derivative[2][f]"')

    def test_derivatives_next_to_comments_and_strings(self):
        prefix = '(* (* Derivative[2][a] *) *) "Derivative[1][g]" '
        source = json.dumps(prefix + "Derivative[3][f][x]")
        self.assertEqual(render(source), prefix + "f‴[x]")
        self.assertEqual(render(r'SuperscriptBox["f","\[Prime]\[Prime]"]'), "f″")
        self.assertEqual(render('"Derivative[1][f_]"'), "Derivative[1][f_]")

    def test_derivative_tag_preserves_order(self):
        box = (
            r'SuperscriptBox["\[Psi]",TagBox[RowBox[{"(",RowBox[{"0",",","2"}],")"}],'
            r"Derivative],MultilineFunction->None]"
        )
        self.assertEqual(render(box), "ψ⁽⁰,²⁾")
        higher = box.replace('"0",",","2"', '"0",",","0",",","0",",","0",",","1"')
        self.assertEqual(render(higher), "ψ⁽⁰,⁰,⁰,⁰,¹⁾")
        self.assertEqual(render(box.replace('"0",",","2"', '"2",",","0"')), "ψ⁽²,⁰⁾")
        self.assertEqual(render('SuperscriptBox["f","2"]'), "f^2")

    def test_limits_and_scripts(self):
        box = r'SubsuperscriptBox["T","\[Mu]","\[Nu]"]'
        self.assertEqual(render(box), "T_{μ}^{ν}")
        self.assertNotEqual(render(box), render(box.replace("Mu", "Nu")))
        self.assertIn("Subsuperscript", render(box, raw=True))
        self.assertEqual(render(r'UnderscriptBox["\[Sum]","i"]'), "∑[i]")
        self.assertEqual(
            render(r'UnderoverscriptBox["\[Product]",RowBox[{"i","=","1"}],"n"]'), "∏[i = 1 … n]"
        )
        self.assertEqual(render(r'UnderoverscriptBox["x","a","b"]'), "Underoverscript[x, a, b]")

    def test_vectors(self):
        self.assertEqual(render(r'OverscriptBox["v","\[RightArrow]"]'), "v⃗")
        self.assertEqual(render('OverscriptBox["α","→"]'), "α⃗")
        self.assertEqual(render('OverscriptBox["xy","→"]'), "Overscript[xy, →]")
        self.assertEqual(render('OverscriptBox["v","→"]', raw=True), "Overscript[v, →]")
        expression = r"Vector \!\(\*OverscriptBox[\(v\), \(\[RightArrow]\)]\)"
        self.assertEqual(render(json.dumps(expression)), "Vector v⃗")
