import json
import unittest

from mmadiff.changes import _cells, _summary, moved_cells
from mmadiff.notebook import Cell
from mmadiff.render import to_diff


def row(*parts):
    return to_diff(
        [Cell((1,), "Input", "BoxData[RowBox[{" + ", ".join(map(json.dumps, parts)) + "}]]")]
    )


class ChangeTests(unittest.TestCase):
    def test_term_edit(self):
        source = ["a", "+", "b", "+", "c", "-", "d", "+", "e"]
        before = row(*source).splitlines()
        source[5:7] = ["+", "coefficient" * 10]
        after = row(*source).splitlines()
        self.assertEqual(len(before), 6)
        self.assertEqual([a for a, b in zip(before, after, strict=True) if a != b], ["  - d"])

    def test_padding(self):
        self.assertEqual(row("a", " ", "+", "  ", "b"), row("a", "+", "b"))
        self.assertNotEqual(row("a", " ", "b"), row("ab"))
        self.assertNotEqual(row('"a  b"'), row('"a b"'))

    def test_moves(self):
        block = "[Input]\nx\ny\n\n"
        old = "[Section] A\n\n" + block + "[Input]\nb\n\n[Section] B\n\n[Text]\nc\n"
        new = old.replace(block, "") + "\n" + block
        self.assertEqual(list(moved_cells(old, new)), [(2, 5, "[Input]")])
        for before, after in [
            (old, "[Input]\na\n\n" + old),
            (block + old, block + new),
            (old, new.replace("x", "z")),
        ]:
            self.assertFalse(list(moved_cells(before, after)))

    def test_counts_include_duplicates(self):
        before = ["[Input]\nx", "[Input]\nx", "[Text]\nold", "[Code]\na"]
        after = ["[Input]\nx", "[Text]\nnew", "[Section] A", "[Section] B"]
        self.assertEqual(list(_summary(before, after)), ["Cells: 2 added, 2 removed, 1 modified\n"])
        self.assertEqual(list(_summary(before, before)), [])
        self.assertEqual(_cells(""), [])

    def test_focus_is_bounded(self):
        formula = "[Code]\n" + "x" * 70 + " + α * r"
        self.assertIn('Cell 1: "α" → "β"\n', list(_summary([formula], [formula.replace("α", "β")])))
        self.assertEqual(len(list(_summary([formula], [formula + "\nmore"]))), 1)

    def test_multiple_edits(self):
        formula = "[Input]\nHamiltonian = 2 * kinetic + 3 * potential\n  + 4 * spin"
        after = formula.replace("2", "7").replace("3", "8").replace("4", "9")
        self.assertIn(
            'Cell 1: "2" → "7", "3" → "8", "4" → "9"\n', list(_summary([formula], [after]))
        )
