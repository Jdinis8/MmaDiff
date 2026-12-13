"""Convert common notebook boxes to Markdown without evaluation."""

import html
import re
from collections.abc import Iterable

from .notebook import Cell, NotebookError, _Cursor

_HEADINGS = {"Title": 1, "Subtitle": 2, "Section": 2, "Subsection": 3, "Subsubsection": 4}
_ESCAPES = {"n": "\n", "r": "\r", "t": "\t", '"': '"', "\\": "\\", "<": "", ">": ""}
_GREEK = [
    "alpha",
    "beta",
    "gamma",
    "delta",
    "epsilon",
    "zeta",
    "eta",
    "theta",
    "iota",
    "kappa",
    "lambda",
    "mu",
    "nu",
    "xi",
    "pi",
    "rho",
    "sigma",
    "tau",
    "upsilon",
    "phi",
    "chi",
    "psi",
    "omega",
]
_SYMBOLS = {name.title(): "\\" + name + " " for name in _GREEK}
for name in [
    "Gamma",
    "Delta",
    "Theta",
    "Lambda",
    "Xi",
    "Pi",
    "Sigma",
    "Upsilon",
    "Phi",
    "Psi",
    "Omega",
]:
    _SYMBOLS["Capital" + name] = "\\" + name + " "
_SYMBOLS.update(
    {
        "Infinity": r"\infty ",
        "Times": r"\times ",
        "Rule": r"\to ",
        "InvisibleTimes": r"\,",
        "ScriptL": r"\ell ",
        "FinalSigma": r"\varsigma ",
        "Equal": "=",
        "LessEqual": r"\le ",
        "GreaterEqual": r"\ge ",
    }
)
_FUNCTIONS = {"Sin", "Cos", "Tan", "Exp", "Log", "Sinh", "Cosh", "Tanh"}


def _string(token: str) -> str:
    value = re.sub(r"\\\r?\n[ \t]*", "", token[1:-1])
    value = re.sub(r'\\([nrt"\\<>])', lambda m: _ESCAPES[m[1]], value)
    return value.replace(r"\[IndentingNewLine]", "\n")


def _literal(value: str, mode: str) -> str:
    if mode == "text":
        return re.sub(r"([\\*_\[\]`$#])", r"\\\1", html.escape(value, quote=False))
    if mode in ("code", "plain"):
        return value
    if value in _FUNCTIONS:
        return "\\" + value.lower() + " "
    if value == " ":
        return r"\,"
    if value in ("{", "}", "_", "$", "%", "#", "&"):
        return "\\" + value
    if re.search(r'[{}_$%#&^~"\n]', value):
        raise NotebookError("unsupported math token")

    def symbol(match):
        if match[1] not in _SYMBOLS:
            raise NotebookError(f"unsupported symbol {match[1]}")
        return _SYMBOLS[match[1]]

    return re.sub(r"\\\[([A-Za-z]+)\]|\\", symbol, value)


class _Boxes(_Cursor):
    def render(self, mode: str) -> str:
        head = self.token
        if not head:
            raise NotebookError("missing box")
        self.take(head)
        if head.startswith('"'):
            return _literal(_string(head), mode)
        if head == "{":
            parts = []
            while self.token != "}":
                parts.append(self.render(mode))
                if self.token != "}":
                    self.take(",")
            self.take("}")
            return "".join(parts)
        self.take("[")
        if head == "Cell" and mode in ("text", "plain"):
            value = self.render("code" if mode == "plain" else "math")
            self.finish()
            return f"${value}$"
        if head in ("StyleBox", "FormBox"):
            value = self.render(mode)
            self.finish()
            return value
        if head in ("BoxData", "TextData", "RowBox"):
            value = self.render(mode)
        elif head == "SqrtBox":
            arg = self.render(mode)
            value = rf"\sqrt{{{arg}}}" if mode == "math" else f"Sqrt[{arg}]"
        elif head in ("FractionBox", "SuperscriptBox", "SubscriptBox", "OverscriptBox"):
            compound = self.token == "RowBox"
            a = self.render(mode)
            self.take(",")
            b = self.render(mode)
            if mode == "math":
                if compound and head in ("SuperscriptBox", "SubscriptBox"):
                    a = rf"\left({a}\right)"
                value = {
                    "FractionBox": rf"\frac{{{a}}}{{{b}}}",
                    "SuperscriptBox": rf"{{{a}}}^{{{b}}}",
                    "SubscriptBox": rf"{{{a}}}_{{{b}}}",
                    "OverscriptBox": rf"\overset{{{b}}}{{{a}}}",
                }[head]
            else:
                value = {
                    "FractionBox": f"(({a})/({b}))",
                    "SuperscriptBox": f"(({a})^({b}))",
                    "SubscriptBox": f"Subscript[{a}, {b}]",
                    "OverscriptBox": f"Overscript[{a}, {b}]",
                }[head]
        else:
            raise NotebookError(f"unsupported box {head}")
        self.take("]")
        return value


def _fence(source: str) -> str:
    size = max((len(run) for run in re.findall(r"`+", source)), default=0)
    fence = "`" * max(3, size + 1)
    return f"{fence}wolfram\n{source}\n{fence}"


def _content(cell: Cell, mode: str) -> str:
    boxes = _Boxes(cell.content)
    value = boxes.render(mode)
    if boxes.token:
        raise NotebookError("trailing box content")
    return value


def _block(cell: Cell, math_inputs: bool) -> str:
    style = cell.style
    mode = "text"
    if style in ("Input", "Code", "Output", "Print", "Message"):
        mode = "math" if style == "Output" or (style == "Input" and math_inputs) else "code"
    try:
        value = _content(cell, mode)
    except (NotebookError, RecursionError) as exc:
        path = ".".join(map(str, cell.path))
        reason = _literal(str(exc), "text")
        return f"**Cell {path} · raw source** ({reason})\n\n{_fence(cell.content)}"
    if mode == "code":
        return _fence(value)
    if mode == "math":
        return f"$$\n{value}\n$$"
    if style in _HEADINGS:
        return "#" * _HEADINGS[style] + " " + value
    return value


def to_markdown(
    cells: Iterable[Cell], *, math_inputs: bool = False, include_outputs: bool = True
) -> str:
    """Render cells in order, retaining the raw source for unsupported boxes."""
    blocks = [
        _block(cell, math_inputs)
        for cell in cells
        if include_outputs or cell.style not in ("Output", "Print", "Message")
    ]
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def to_diff(cells: Iterable[Cell], *, include_outputs: bool = True) -> str:
    """Keep stable style labels without renumbering cells after an insertion."""
    blocks = []
    for cell in cells:
        if not include_outputs and cell.style in ("Output", "Print", "Message"):
            continue
        try:
            value = _content(cell, "plain")
        except (NotebookError, RecursionError):
            value = cell.content
        blocks.append(f"[{cell.style or 'Cell'}]\n{value}\n")
    return "\n".join(blocks)
