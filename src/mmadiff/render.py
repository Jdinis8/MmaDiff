"""Convert common notebook boxes to Markdown without evaluation."""

import hashlib
import html
import re
from collections.abc import Iterable
from pathlib import Path
from urllib.parse import quote

from . import code
from .graphics import render_svg
from .notebook import Cell, NotebookError, _Cursor, _tokens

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
        "EmptyDownTriangle": r"\triangledown ",
        "EmptyUpTriangle": r"\triangle ",
        "InvisibleSpace": r"\,",
        "Del": r"\nabla ",
        "LeoSign": "♌",
        "PartialD": r"\partial ",
        "Nabla": r"\nabla ",
        "Sum": r"\sum ",
        "Product": r"\prod ",
        "PlusMinus": r"\pm ",
        "NotEqual": r"\ne ",
        "Element": r"\in ",
        "RightArrow": r"\rightarrow ",
        "LeftArrow": r"\leftarrow ",
        "Infinity": r"\infty ",
        "Times": r"\times ",
        "Rule": r"\to ",
        "RuleDelayed": r"\mathrel{:\!>} ",
        "InvisibleTimes": r"\,",
        "ScriptCapitalE": r"\mathcal{E}",
        "CenterDot": r"\cdot ",
        "Congruent": r"\equiv ",
        "DifferentialD": r"\,\mathrm{d}",
        "Ellipsis": r"\ldots ",
        "Integral": r"\int ",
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


def _graphic(cell: Cell) -> str | None:
    """Fingerprint the saved expression, including styles and compressed coordinates."""
    if cell.style not in ("Output", "Print") or "Graphics" not in cell.content:
        return None
    previous = ""
    for token, _ in _tokens(cell.content):
        if token == "[" and previous in ("GraphicsBox", "Graphics3DBox"):
            digest = hashlib.sha256(cell.content.encode("utf-8")).hexdigest()[:16]
            return f"{previous} · SHA-256 {digest}"
        previous = token
    return None


def _tensor(expr: str, display: str) -> str:
    """Translate simple xTensor slots, preserving the order of upper and lower indices."""
    symbol = r"(?:[a-zA-Z]|\\\[[a-zA-Z]+\])(?:[a-zA-Z0-9]|\\\[[a-zA-Z]+\])*"
    # xAct wraps pattern indices in a type test. Keep the exact test in the
    # underlying expression and use the displayed pattern for its math label.
    expr = re.sub(
        r"PatternTest\[\s*Pattern\[(\w+),\s*Blank\[(?:Symbol)?\]\],\s*[\w\x60]+Q\]",
        r"\1",
        expr,
    )
    match = re.fullmatch(rf"({symbol})(?:\[(\d+)\])?\[([^\[\]]*)\]", expr)
    if not match:
        raise NotebookError("unsupported tensor")
    grid = _Boxes(display)
    for token in ("StyleBox", "[", "GridBox", "[", "{", "{"):
        grid.take(token)
    result = grid.render("math")
    grid.take(",")
    for token in ("StyleBox", "[", "GridBox", "[", "{"):
        grid.take(token)
    rows = []
    for _ in range(2):
        if rows:
            grid.take(",")
        grid.take("{")
        row = []
        while grid.token != "}":
            row.append(grid.render("math"))
            if grid.token != "}":
                grid.take(",")
        grid.take("}")
        rows.append(row)
    grid.take("}")
    slots = match[3].split(",")
    if any(len(row) != len(slots) for row in rows):
        raise NotebookError("inconsistent tensor slots")
    for i, slot in enumerate(slots):
        index = slot.strip()
        if not re.fullmatch(rf"-?{symbol}", index):
            raise NotebookError("unsupported tensor index")
        lower = index.startswith("-")
        label = rows[int(lower)][i]
        if label in ("", r"\,") or rows[int(not lower)][i] not in ("", r"\,"):
            raise NotebookError("inconsistent tensor index")
        result += ("{}_{" if lower else "{}^{") + label + "}"
    return result


class _Boxes(_Cursor):
    def grid(self, mode):
        rows = []
        self.take("{")
        while self.token != "}":
            self.take("{")
            row = []
            while self.token != "}":
                row.append(self.render(mode))
                if self.token != "}":
                    self.take(",")
            self.take("}")
            if not row or (rows and len(row) != len(rows[0])):
                raise NotebookError("irregular grid")
            rows.append(row)
            if self.token != "}":
                self.take(",")
        self.take("}")
        self.finish()
        if not rows:
            raise NotebookError("empty grid")
        if mode == "math":
            body = r" \\ ".join(" & ".join(row) for row in rows)
            return r"\begin{matrix}" + body + r"\end{matrix}"
        return "{" + ", ".join("{" + ", ".join(row) + "}" for row in rows) + "}"

    def message(self):
        fields = _Cursor(self.argument())
        self.take(",")
        if self.argument() not in ('"MessageTemplate"', '"MessageTemplate2"'):
            raise NotebookError("unsupported message template")
        self.finish()
        fields.take("{")
        values = []
        for _ in range(3):
            if values:
                fields.take(",")
            if not fields.token.startswith('"'):
                raise NotebookError("unexpected message field")
            values.append(_string(fields.token))
            fields.take(fields.token)
        name, tag, body = values
        if body.startswith('"') and body.endswith('"'):
            body = _string(body)

        def inline(match):
            boxes = _Boxes(match[1])
            value = boxes.render("code")
            if boxes.token:
                raise NotebookError("unknown message content")
            return value

        body = re.sub(r"\\!\\\(\\\*(.*?)\\\)", inline, body, flags=re.DOTALL)
        return f"{name}::{tag}: {body}"

    def interpretation(self, mode: str) -> str:
        if mode == "text":
            raise NotebookError("unsupported interpretation")
        display = self.argument()
        self.take(",")
        meaning = self.argument()
        self.finish()
        series = meaning.startswith("SeriesData[")
        if mode in ("code", "plain") and meaning.startswith("SequenceForm["):
            return meaning
        if not series and not display.startswith("StyleBox["):
            raise NotebookError("unsupported interpretation")
        if mode != "math":
            return meaning
        plain = re.sub(r"\\\r?\n\s*", "", meaning).replace("$CellContext`", "")
        if re.match(r"StyleBox\s*\[\s*GridBox\s*\[", display):
            return _tensor(plain, display)
        boxes = _Boxes(display)
        result = boxes.render("math")
        if boxes.token:
            raise NotebookError("trailing interpretation content")
        return result

    def render(self, mode: str, *, row=False) -> str:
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
            if row and mode in ("code", "plain"):
                return code.row(parts)
            return "".join(parts)
        self.take("[")
        if head == "GridBox":
            return self.grid(mode)
        if head == "TemplateBox" and mode in ("code", "plain"):
            return self.message()
        if head == "TagBox":
            value = self.render(mode)
            self.take(",")
            tag = self.argument()
            if not re.search(r"\b(?:MatrixForm|TableForm|Grid)\b", tag):
                raise NotebookError("unsupported TagBox")
            self.finish()
            return value
        if head == "InterpretationBox":
            return self.interpretation(mode)
        if head == "Cell" and mode in ("text", "plain"):
            value = self.render("code" if mode == "plain" else "math")
            self.finish()
            return f"${value}$"
        if head in ("StyleBox", "FormBox", "AdjustmentBox", "ButtonBox"):
            value = self.render(mode)
            self.finish()
            return value
        if head in ("BoxData", "TextData", "RowBox"):
            value = self.render(mode, row=head == "RowBox")
        elif head == "SubsuperscriptBox":
            base = self.render(mode)
            self.take(",")
            lower = self.render(mode)
            self.take(",")
            upper = self.render(mode)
            if mode == "math":
                value = rf"{{{base}}}_{{{lower}}}^{{{upper}}}"
            else:
                value = f"Subsuperscript[{base}, {lower}, {upper}]"
        elif head == "SqrtBox":
            arg = self.render(mode)
            value = rf"\sqrt{{{arg}}}" if mode == "math" else f"Sqrt[{arg}]"
        elif head in (
            "FractionBox",
            "SuperscriptBox",
            "SubscriptBox",
            "OverscriptBox",
            "UnderscriptBox",
        ):
            compound = self.token == "RowBox"
            a = self.render(mode)
            self.take(",")
            if head == "OverscriptBox" and mode == "math" and self.token == '"^"':
                self.take('"^"')
                self.take("]")
                return rf"\hat{{{a}}}"
            b = self.render(mode)
            if mode == "math":
                if compound and head in ("SuperscriptBox", "SubscriptBox"):
                    a = rf"\left({a}\right)"
                value = {
                    "FractionBox": rf"\frac{{{a}}}{{{b}}}",
                    "SuperscriptBox": rf"{{{a}}}^{{{b}}}",
                    "SubscriptBox": rf"{{{a}}}_{{{b}}}",
                    "UnderscriptBox": rf"\underset{{{b}}}{{{a}}}",
                    "OverscriptBox": rf"\overset{{{b}}}{{{a}}}",
                }[head]
            else:
                if head == "FractionBox":
                    value = code.fraction(a, b)
                elif head == "SuperscriptBox":
                    value = code.power(a, b)
                else:
                    value = f"{head.removesuffix('Box')}[{a}, {b}]"
        else:
            raise NotebookError(f"unsupported box {head}")
        self.take("]")
        return value


def _fence(source: str) -> str:
    size = max((len(run) for run in re.findall(r"`+", source)), default=0)
    fence = "`" * max(3, size + 1)
    return f"{fence}wolfram\n{source}\n{fence}"


def _content(cell: Cell, mode: str) -> str:
    # Older front ends serialize literal boxes between escaped parentheses.
    legacy = re.fullmatch(r"BoxData\[\s*\\\((.*)\\\)\s*\]", cell.content, re.DOTALL)
    if legacy and mode in ("plain", "code"):
        return legacy[1]
    boxes = _Boxes(cell.content)
    value = boxes.render(mode)
    if boxes.token:
        raise NotebookError("trailing box content")
    return value


def _block(cell: Cell, math_inputs: bool, report=None) -> str:
    style = cell.style
    mode = "text"
    if style in ("Input", "Code", "Output", "Print", "Message"):
        mode = "math" if style == "Output" or (style == "Input" and math_inputs) else "code"
    if re.match(r"BoxData\[\s*\\\(", cell.content):
        mode = "code"
    if style == "Output" and re.fullmatch(r'BoxData\[\s*"\$[a-zA-Z]+"\s*\]', cell.content):
        mode = "code"
    if style == "Output" and re.fullmatch(
        r'BoxData\[\s*"\\<\\".*\\"\\>"\s*\]', cell.content, re.DOTALL
    ):
        mode = "code"
    try:
        value = _content(cell, mode)
    except (NotebookError, RecursionError) as exc:
        path = ".".join(map(str, cell.path))
        if report is not None:
            report["fallbacks"].append({"path": path, "style": style, "reason": str(exc)})
        reason = _literal(str(exc), "text")
        return f"**Cell {path} · raw source** ({reason})\n\n{_fence(cell.content)}"
    if mode == "code":
        return _fence(value)
    if mode == "math":
        block = f"$$\n{value}\n$$"
        if "InterpretationBox" in cell.content:
            try:
                meaning = _content(cell, "plain")
            except (NotebookError, RecursionError):
                meaning = cell.content
            block += (
                "\n\n<details><summary>Wolfram expression</summary>\n\n"
                f"{_fence(meaning)}\n\n</details>"
            )
        return block
    if style in _HEADINGS:
        return "#" * _HEADINGS[style] + " " + value
    return value


def to_markdown(
    cells: Iterable[Cell],
    *,
    math_inputs: bool = False,
    include_outputs: bool = True,
    destination: Path | None = None,
    assets: dict[Path, bytes] | None = None,
    report: dict | None = None,
    fingerprints: bool = True,
) -> str:
    """Render cells in order, retaining the raw source for unsupported boxes."""
    if report is not None:
        report.update(total=0, omitted=0, graphics=0, fallbacks=[])
    blocks = []
    for cell in cells:
        if report is not None:
            report["total"] += 1
        if not include_outputs and cell.style in ("Output", "Print", "Message"):
            if report is not None:
                report["omitted"] += 1
            continue
        graphic = _graphic(cell)
        if report is not None and graphic:
            report["graphics"] += 1
        if (
            destination is not None
            and assets is not None
            and cell.style == "Output"
            and "GraphicsBox" in cell.content
        ):
            svg = render_svg(cell.content)
            if svg is not None:
                path = ".".join(map(str, cell.path))
                name = f"{destination.stem}.figure-{path}.svg"
                assets[destination.with_name(name)] = svg
                blocks.append(
                    f"![Figure {path}]({quote(name)})\n\n"
                    "<details><summary>Graphics source</summary>\n\n"
                    f"{_fence(cell.content)}\n\n</details>"
                )
                continue
        if graphic and fingerprints:
            block = f"**{graphic}**"
            if len(cell.content) <= 300 or assets is not None:
                block += "\n\n" + _fence(cell.content)
            blocks.append(block)
        else:
            blocks.append(_block(cell, math_inputs, report))
    if report is not None:
        report["rendered"] = report["total"] - report["omitted"] - len(report["fallbacks"])
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def to_diff(cells: Iterable[Cell], *, include_outputs=True, fingerprints=True) -> str:
    """Keep stable style labels without renumbering cells after an insertion."""
    blocks = []
    for cell in cells:
        if not include_outputs and cell.style in ("Output", "Print", "Message"):
            continue
        try:
            graphic = _graphic(cell) if fingerprints else None
            value = graphic if graphic and len(cell.content) > 300 else _content(cell, "plain")
        except (NotebookError, RecursionError):
            value = cell.content
        blocks.append(f"[{cell.style or 'Cell'}]\n{value}\n")
    return "\n".join(blocks)
