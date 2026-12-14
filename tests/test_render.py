import subprocess
import tempfile
import unittest
from pathlib import Path

from mmadiff.notebook import Cell, read_notebook
from mmadiff.render import to_diff, to_markdown

EXAMPLES = Path(__file__).parent / "notebooks"


class RenderTests(unittest.TestCase):
    def test_markdown(self):
        cells = read_notebook(EXAMPLES / "basics.nb")
        self.assertEqual(
            to_markdown(cells),
            "# A first calculation\n\nTry changing 2 to 3 and compare the saved result.\n\n"
            "```wolfram\n2 + 2\n```\n\n$$\n4\n$$\n",
        )

    def test_orbit(self):
        cells = read_notebook(EXAMPLES / "orbit.nb")
        self.assertIn("The eccentric anomaly is u.", to_diff(cells))
        code = to_markdown(cells)
        self.assertIn("r = a (1 - e Cos[u])", code)
        self.assertIn("n = Sqrt[G M / a^3]", code)
        self.assertIn("The eccentric anomaly is $u$.", code)
        math = to_markdown(cells, math_inputs=True)
        self.assertIn(r"n=\sqrt{\frac{G\,M}{{a}^{3}}}", math)
        self.assertIn(r"\cos [u]", math)

    def test_compound_power(self):
        source = 'BoxData[SuperscriptBox[RowBox[{"a","+","b"}],"2"]]'
        cell = Cell((1,), "Input", source)
        self.assertIn("(a + b)^2", to_markdown([cell]))
        self.assertIn(r"{\left(a+b\right)}^{2}", to_markdown([cell], math_inputs=True))

    def test_greek_and_subscript(self):
        cell = Cell((1,), "Output", r'BoxData[SubscriptBox["\[CapitalDelta]","\[Mu]"]]')
        self.assertIn(r"{\Delta }_{\mu }", to_markdown([cell]))

    def test_preserves_unknown_nested_boxes(self):
        raw = 'BoxData[RowBox[{"x", "+", InterpretationBox["a", hidden]}]]'
        result = to_markdown([Cell((2, 1), "Output", raw)])
        self.assertNotIn("Cell 2.1", result)
        self.assertIn("SHA-256", result)
        self.assertNotIn(raw, result)
        self.assertIn(raw, to_markdown([Cell((2, 1), "Output", raw)], raw=True))

    def test_fences_and_text(self):
        cells = [Cell((1,), "Input", '"```"'), Cell((2,), "Text", '"<b>text</b>"')]
        result = to_markdown(cells)
        self.assertIn("````wolfram\n```\n````", result)
        self.assertIn("&lt;b&gt;", result)

    def test_graphics(self):
        cells = read_notebook(EXAMPLES / "graphics.nb")
        self.assertNotIn(cells[-1].content, to_markdown(cells))
        self.assertIn(cells[-1].content, to_markdown(cells, raw=True))
        self.assertNotIn("GraphicsBox", to_markdown(cells, include_outputs=False))

    def test_plain_default(self):
        path = EXAMPLES / "orbit.nb"
        cmd = ["mmadiff", "convert", path]
        text = subprocess.check_output(cmd, text=True)
        self.assertEqual(text, subprocess.check_output(["mmadiff", "textconv", path], text=True))
        self.assertIn("n = Sqrt[G M / a^3]", text)
        self.assertNotIn("\x60\x60\x60", text)
        self.assertNotIn("$", text)
        self.assertIn(
            "# Keplerian orbits", subprocess.check_output([*cmd, "--markdown"], text=True)
        )

    def test_plain_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "orbit.txt"
            cmd = ["mmadiff", "convert", EXAMPLES / "orbit.nb", "-o", dest]
            subprocess.run(cmd, check=True)
            text = dest.read_text(encoding="utf-8")
            self.assertIn("The eccentric anomaly is u.", text)
            self.assertNotIn("BoxData", text)
            for flag in ("--markdown", "--graphics"):
                result = subprocess.run([*cmd, flag], check=False, capture_output=True)
                self.assertEqual(result.returncode, 2)
            self.assertEqual(dest.read_text(encoding="utf-8"), text)

    def test_convert_cli(self):
        path = EXAMPLES / "basics.nb"
        result = subprocess.run(
            ["mmadiff", "convert", path, "--markdown", "--math-inputs", "--no-outputs"],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertTrue(result.stdout.endswith("$$\n2+2\n$$\n"))

    def test_tensor_slots(self):
        source = r"""BoxData[InterpretationBox[
          StyleBox[GridBox[{{"\\[Epsilon]", StyleBox[GridBox[{
            {"a"," ","c"}, {" ","b"," "}}]]}}]],
          epsilon[a,-b,c], Editable->False]]"""
        cell = Cell((1,), "Output", source)
        text = to_markdown([cell])
        self.assertIn(r"\epsilon {}^{a}{}_{b}{}^{c}", text)
        self.assertIn("epsilon[a,-b,c]", to_markdown([cell], raw=True))
        self.assertIn("epsilon[a,-b,c]", to_diff([cell]))
        mismatch = Cell((1,), "Output", source.replace("-b", "b"))
        self.assertIn("inconsistent tensor index", to_markdown([mismatch]))

    def test_series_display_and_meaning(self):
        raw = 'BoxData[InterpretationBox[RowBox[{"1","+","x"}],SeriesData[x,0,{1,1},0,2,1]]]'
        text = to_markdown([Cell((1,), "Output", raw)])
        self.assertIn("$$\n1+x\n$$", text)
        self.assertIn(
            "SeriesData[x,0,{1,1},0,2,1]", to_markdown([Cell((1,), "Output", raw)], raw=True)
        )

    def test_large_graphics_fingerprint(self):
        def graphic(radius):
            data = "A" * 1000
            raw = f'BoxData[Graphics3DBox[SphereBox[{{0,0,0}},{radius}],Label->"{data}"]]'
            return [Cell((1,), "Output", raw)]

        for render in (to_diff, to_markdown):
            self.assertIn("A" * 1000, render(graphic(1), fingerprints=False))
            self.assertNotEqual(render(graphic(1)), render(graphic(2)))
            self.assertIn("Graphics3DBox", render(graphic(1)))
            self.assertLess(len(render(graphic(1))), 100)

    def test_component_slots(self):
        raw = r"""BoxData[InterpretationBox[StyleBox[GridBox[{
            {"g",StyleBox[GridBox[{{"i"," "},{" ","2"}}]]}
        }]], metric[{i,spher},{2,-spher}]]]"""
        cell = Cell((1,), "Output", raw)
        self.assertIn("g{}^{i}{}_{2}", to_markdown([cell]))
        self.assertIn("metric[{i,spher},{2,-spher}]", to_markdown([cell], raw=True))
        bad = Cell((1,), "Output", raw.replace("-spher", "spher"))
        self.assertIn("inconsistent tensor index", to_markdown([bad]))

    def test_prime_and_styled_letters(self):
        raw = r"""BoxData[RowBox[{"\[Sqrt]",
          SuperscriptBox["\[ScriptCapitalL]","\[Prime]",MultilineFunction->None]}]]"""
        cell = Cell((1,), "Output", raw)
        self.assertIn(r"\sqrt{{\mathcal{L}}^{\prime }}", to_markdown([cell]))
        self.assertIn(r"\[ScriptCapitalL]'", to_diff([cell]))

    def test_tensor_inside_derivative(self):
        raw = r"""BoxData[InterpretationBox[StyleBox[RowBox[{
            SubscriptBox["\[Del]","a"],
            GridBox[{{"A",StyleBox[GridBox[{{" "},{"b"}}]]}}]}]],CD[-a][A[-b]]]]"""
        result = to_markdown([Cell((1,), "Output", raw)])
        self.assertIn(r"{\nabla }_{a}A{}_{b}", result)
        self.assertNotIn("matrix", result)

    def test_shortened_output(self):
        source = 'BoxData[TemplateBox[<|"stored"->False|>,"OutputSizeLimitTemplate"]]'
        cell = Cell((1,), "Output", source)
        result = to_markdown([cell])
        self.assertIn("Mathematica shortened this output", result)
        self.assertNotIn(source, result)
        self.assertIn(source, to_markdown([cell], raw=True))
