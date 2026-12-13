"""Generated stress cases that run in CI without a Wolfram installation."""

import unittest

from mmadiff.notebook import NotebookError, parse_notebook
from mmadiff.render import to_diff, to_markdown


class StressTests(unittest.TestCase):
    def test_legacy_box_delimiters(self):
        # A displayed star can look like a comment. Parentheses may span cells.
        box = r'\(\(*\) \((a\) "literal \\)" (*\(*\)*)\)'
        src = "Notebook[{Cell[BoxData[" + box + '], "Input"], Cell["end","Text"]}]'
        cells = parse_notebook(src)
        self.assertEqual(cells[0].content, f"BoxData[{box}]")
        self.assertEqual(cells[1].content, '"end"')
        self.assertIn(box[2:-2], to_markdown(cells))
        with self.assertRaisesRegex(NotebookError, "Unclosed literal box"):
            parse_notebook(r"Notebook[{Cell[BoxData[\(a]]}]")

    def test_inline_box_in_message(self):
        src = (
            r'Notebook[{Cell[BoxData[TemplateBox[{"f","tag",'
            r'"See \\!\\(\\*RowBox[{\"x\",\"+\",\"1\"}]\\) here"},"MessageTemplate2"]],"Message"]}]'
        )
        cells = parse_notebook(src)
        for render in (to_markdown, to_diff):
            self.assertIn("f::tag: See x + 1 here", render(cells))

    def test_template_slot_retains_defaults(self):
        slot = 'TemplateSlot["key", DefaultValue -> {Cell["default", "Text"]}]'
        src = "Notebook[{" + slot + ' (* annotation *), Cell["after", "Text"]}]'
        cells = parse_notebook(src)
        self.assertEqual([c.path for c in cells], [(1,), (2,)])
        self.assertEqual(cells[0].content, slot)
        report = {}
        self.assertIn(slot, to_markdown(cells, report=report, raw=True))
        self.assertEqual([item["path"] for item in report["fallbacks"]], ["1"])
        self.assertIn(slot, to_diff(cells, raw=True))
        with self.assertRaises(NotebookError):
            parse_notebook("Notebook[{TemplateSlot[]}]")

    def test_line_endings(self):
        src = 'Notebook[{Cell[BoxData[\\\nRowBox[{"a",\n"b"}]], "Input"]}]'
        for ending in ("\r", "\r\n"):
            self.assertEqual(parse_notebook(src), parse_notebook(src.replace("\n", ending)))

    def test_large_grouped_notebook(self):
        groups = [
            f'Cell[CellGroupData[{{Cell[BoxData["value{i}"], "Input"],'
            'Cell[BoxData["987654321"], "Output"]}, Closed]]'
            for i in range(1500)
        ]
        src = "Notebook[{" + ",\n".join(groups) + "}]"
        original = parse_notebook(src)
        self.assertEqual(len(original), 3000)
        self.assertEqual(original[-1].path, (1500, 2))
        edited = parse_notebook(src.replace("value799", "singleChange"))
        for render in (to_diff, to_markdown):
            before = render(original)
            self.assertEqual(before.count("value"), 1500)
            self.assertEqual(render(edited), before.replace("value799", "singleChange"))
            self.assertNotIn("987654321", render(original, include_outputs=False))

    def test_large_unsupported_box_and_truncation(self):
        payload = r"\"](*Cell[{}]*)λ" * 65536
        box = f'BoxData[UnknownBox["{payload}"]]'
        src = "Notebook[{Cell[" + box + ', "Output"]}]'
        cells = parse_notebook(src)
        self.assertIn(box, to_markdown(cells, raw=True))
        self.assertIn(box, to_diff(cells, raw=True))
        with self.assertRaisesRegex(NotebookError, "Unclosed string"):
            parse_notebook(src[: len(src) // 2])

    def test_deep_nesting(self):
        def nested(levels):
            return (
                "Notebook[{"
                + "Cell[CellGroupData[{" * levels
                + 'Cell["ok"]'
                + "},Open]]" * levels
                + "}]"
            )

        self.assertEqual(parse_notebook(nested(60))[0].path, (1,) * 61)
        with self.assertRaisesRegex(NotebookError, "too deeply"):
            parse_notebook(nested(5000))
