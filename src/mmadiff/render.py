"""Convert common notebook boxes to Markdown without evaluation."""

import hashlib
import html
import re
from collections.abc import Iterable
from pathlib import Path
from urllib.parse import quote

from . import code, xact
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
        "CurlyTheta": r"\vartheta ",
        "EmptySquare": r"\square ",
        "CapitalChi": "X",
        "CapitalAlpha": "A",
        "CapitalBeta": "B",
        "CapitalMu": "M",
        "Dagger": r"\dagger ",
        "DoubleDagger": r"\ddagger ",
        "Wedge": r"\wedge ",
        "CircleDot": r"\odot ",
        "CircleTimes": r"\otimes ",
        "CurlyPhi": r"\varphi ",
        "CurlyEpsilon": r"\varepsilon ",
        "ThinSpace": r"\,",
        "NoBreak": "",
        "EmptyDownTriangle": r"\triangledown ",
        "EmptyUpTriangle": r"\triangle ",
        "InvisibleSpace": r"\,",
        "Del": r"\nabla ",
        "Prime": r"\prime ",
        "ExponentialE": r"\mathrm{e}",
        "ImaginaryI": r"\mathrm{i}",
        "VeryThinSpace": r"\,",
        "LeftDoubleBracket": r"[\![",
        "RightDoubleBracket": r"]\!]",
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
# Unicode in code and Git views, LaTeX in display math. Keep unknown names intact.
_CHARACTERS = {
    "Infinity": "∞",
    "Integral": "∫",
    "Sum": "∑",
    "Product": "∏",
    "Del": "∇",
    "PartialD": "∂",
    "DifferentialD": "ⅆ",
    "Dagger": "†",
    "FinalSigma": "ς",
    "RightArrow": "→",
    "LeftArrow": "←",
    "LessEqual": "≤",
    "GreaterEqual": "≥",
    "NotEqual": "≠",
    "Element": "∈",
    "PlusMinus": "±",
    "Times": "×",
}
for _name, _letter in zip(_GREEK, "αβγδεζηθικλμνξπρστυφχψω", strict=True):
    _CHARACTERS[_name.title()] = _letter
    _CHARACTERS["Capital" + _name.title()] = _letter.upper()
    _SYMBOLS.setdefault("Capital" + _name.title(), _letter.upper())

_NAMED = re.compile(r"(?<!\\)\\\[([a-zA-Z]+)\]")


def _unicode(value):
    return _NAMED.sub(lambda match: _CHARACTERS.get(match[1], match[0]), value)


_FUNCTIONS = {"Sin", "Cos", "Tan", "Exp", "Log", "Sinh", "Cosh", "Tanh"}


def _string(token: str) -> str:
    value = re.sub(r"\\\r?\n[ \t]*", "", token[1:-1])
    value = re.sub(r'\\([nrt"\\<>])', lambda m: _ESCAPES[m[1]], value)
    return value.replace(r"\[IndentingNewLine]", "\n")


def _literal(value: str, mode: str) -> str:
    if mode == "text":
        value = _unicode(value)
        for name, char in {
            "CloseCurlyQuote": "’",
            "CapitalAAcute": "Á",
            "EAcute": "é",
            "NTilde": "ñ",
            "OAcute": "ó",
            "ATilde": "ã",
        }.items():
            value = value.replace(rf"\[{name}]", char)
        return re.sub(r"([\\*_\[\]`$#])", r"\\\1", html.escape(value, quote=False))
    if mode in ("code", "plain"):
        return value
    if re.fullmatch(r"[a-zA-Z]+(?:\$\d*)+", value):
        return value.replace("$", r"\$")
    if value == r"\[DoublePrime]":
        return r"\prime\prime "
    if value == "~":
        return r"\sim "
    if re.fullmatch(r"\w+_", value):
        return value[:-1] + r"\_"
    number = re.fullmatch(r"(-?\d+(?:\.\d*)?)\x60?\*\^(-?\d+)", value)
    if number:
        return rf"{number[1]}\times 10^{{{number[2]}}}"
    if value in _FUNCTIONS:
        return "\\" + value.lower() + " "
    if value == " ":
        return r"\,"
    if value in ("{", "}", "_", "$", "%", "#", "&"):
        return "\\" + value
    if re.search(r'[{}_$%#&^~"\n]', value):
        raise NotebookError("unsupported math token")

    def symbol(match):
        styled = re.fullmatch(r"(Script|DoubleStruck|Gothic)Capital([A-Z])", match[1] or "")
        if styled:
            font = {"Script": "mathcal", "DoubleStruck": "mathbb", "Gothic": "mathfrak"}
            return "\\" + font[styled[1]] + "{" + styled[2] + "}"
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
            return f"{previous} · SHA-256 {_digest(cell.content)}"
        previous = token
    return None


class _Boxes(_Cursor):
    interpreted = False
    meanings = None

    def grid(self, mode):
        rows = []
        self.take("{")
        while self.token != "}":
            self.take("{")
            row = []
            while self.token != "}":
                # A derivative may wrap a contracted tensor with a compound
                # label. Inspect the index grid only after reading the label.
                if (
                    self.interpreted
                    and mode == "math"
                    and not rows
                    and len(row) == 1
                    and xact.index_grid(self)
                ):
                    return xact.slots_for_grid(self, row[0])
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

        # Parse one complete box at a time. A quoted label may itself contain
        # an escaped closing parenthesis belonging to another inline box.
        parts = []
        while True:
            prefix, marker, rest = body.partition(r"\!\(\*")
            parts.append(prefix)
            if not marker:
                break
            boxes = _Boxes(rest)
            parts.append(boxes.render("code"))
            if not rest.startswith(r"\)", boxes.pos):
                raise NotebookError("unknown message content")
            body = rest[boxes.pos + 2 :]
        return f"{name}::{tag}: " + "".join(parts)

    def interpretation(self, mode: str) -> str:
        if mode == "text":
            raise NotebookError("unsupported interpretation")
        display = self.argument()
        self.take(",")
        meaning = self.argument()
        self.finish()
        if self.meanings is not None:
            self.meanings.append(meaning)
        series = meaning.startswith("SeriesData[")
        if mode in ("code", "plain") and meaning.startswith("SequenceForm["):
            return meaning
        if not series and not display.startswith("StyleBox["):
            raise NotebookError("unsupported interpretation")
        if mode != "math":
            return meaning
        plain = re.sub(r"\\\r?\n\s*", "", meaning).replace("$CellContext`", "")
        if xact.tensor_display(display):
            return xact.tensor(plain, _Boxes(display))
        boxes = _Boxes(display)
        boxes.interpreted = True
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
            if row and mode == "math" and self.token == r'"\[Sqrt]"':
                self.take(self.token)
                self.take(",")
                arg = self.render(mode)
                self.take("}")
                return rf"\sqrt{{{arg}}}"
            parts = []
            while self.token != "}":
                parts.append(self.render(mode))
                if self.token != "}":
                    self.take(",")
            self.take("}")
            if row and mode in ("code", "plain"):
                return code.row(parts)
            if row and mode == "math":
                return code.math_row(parts)
            return "".join(parts)
        self.take("[")
        if head == "GridBox":
            return self.grid(mode)
        if head == "TemplateBox" and '"OutputSizeLimitTemplate"' in self.source:
            raise NotebookError("Mathematica shortened this output")
        if head == "TemplateBox" and mode in ("code", "plain"):
            return self.message()
        if head == "TagBox":
            value = self.render(mode)
            self.take(",")
            tag = self.argument()
            if tag not in ("Short", "DisplayForm") and not re.search(
                r"\b(?:MatrixForm|TableForm|Grid)\b", tag
            ):
                raise NotebookError("unsupported TagBox")
            self.finish()
            return value
        if head == "InterpretationBox":
            return self.interpretation(mode)
        if head == "Cell" and mode in ("text", "plain"):
            value = self.render("code" if mode == "plain" else "math")
            self.finish()
            return value if mode == "plain" else f"${value}$"
        if head in ("StyleBox", "FormBox", "AdjustmentBox", "ButtonBox"):
            value = self.render(mode)
            self.finish()
            return value
        if head in ("BoxData", "TextData", "RowBox"):
            value = self.render(mode, row=head == "RowBox")
        elif head in ("SubsuperscriptBox", "UnderoverscriptBox"):
            base = self.render(mode)
            self.take(",")
            lower = self.render(mode)
            self.take(",")
            upper = self.render(mode)
            if mode == "math":
                if base in (r"\int ", r"\sum ", r"\prod "):
                    value = rf"{base.strip()}_{{{lower}}}^{{{upper}}}"
                elif head == "UnderoverscriptBox":
                    value = rf"\overset{{{upper}}}{{\underset{{{lower}}}{{{base}}}}}"
                else:
                    value = rf"{{{base}}}_{{{lower}}}^{{{upper}}}"
            else:
                value = f"{head.removesuffix('Box')}[{base}, {lower}, {upper}]"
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
            if head == "SuperscriptBox" and self.token == ",":
                self.take(",")
                if re.sub(r"\s+", "", self.argument()) not in (
                    "MultilineFunction->None",
                    "Rule[MultilineFunction,None]",
                ):
                    raise NotebookError("unsupported superscript option")
            if mode != "math" and head == "SuperscriptBox" and b == r"\[Prime]":
                value = a + "'"
            elif mode == "math":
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


def _content(cell: Cell, mode: str, meanings=None) -> str:
    # Older front ends serialize literal boxes between escaped parentheses.
    legacy = re.fullmatch(r"BoxData\[\s*\\\((.*)\\\)\s*\]", cell.content, re.DOTALL)
    if legacy and mode in ("plain", "code"):
        return legacy[1]
    boxes = _Boxes(cell.content)
    boxes.meanings = meanings
    value = boxes.render(mode)
    if boxes.token:
        raise NotebookError("trailing box content")
    return value


_BOX_SOURCE = re.compile(
    r"\b(BoxData|TextData|CompressedData|(?:Row|Grid|Style|Template|Interpretation|"
    r"Graphics3D|Graphics|Dynamic|Pane|Tag|Form|Overscript|Underscript|Fraction|"
    r"Subscript|Superscript|Subsuperscript|Sqrt|Button|Tooltip|Frame)Box)\s*\["
)


def _inline_boxes(value):
    """Keep the surrounding code when PrintAs or another string embeds a box."""
    parts = []
    start = 0
    while (pos := value.find(r"\!\(\*", start)) >= 0:
        parts.append(value[start:pos])
        box, _ = next(_tokens(value[pos + 2 :]))
        overbar = re.fullmatch(r"\\\(\\\*OverscriptBox\[\\\(([^()]*)\\\),\s*\\\(_\\\)\]\\\)", box)
        if overbar:
            parts.append(f"OverBar[{overbar[1]}]")
        else:
            parts.append(f"⟨inline expression {_digest(box)}⟩")
        start = pos + 2 + len(box)
    return "".join([*parts, value[start:]])


def _embedded_source(value):
    """Summarize a box constructor inside code without losing the rest of the line."""
    parts = []
    start = 0
    while match := _BOX_SOURCE.search(value, start):
        parts.append(value[start : match.start()])
        depth = 1
        for token, pos in _tokens(value[match.end() :]):
            if token == "[":
                depth += 1
            elif token == "]":
                depth -= 1
                if not depth:
                    break
        else:
            raise NotebookError("incomplete embedded box")
        start = match.end() + pos + 1
        digest = _digest(value[match.start() : start])
        parts.append(f"⟨{match[1].removesuffix('Box')} {digest}⟩")
    return "".join([*parts, value[start:]])


def _review(cell, mode, raw, meanings=None):
    value = _content(cell, mode, meanings)
    if raw:
        return value
    if r"\!\(\*" in value:
        value = _inline_boxes(value)
    if _BOX_SOURCE.search(value):
        if mode not in ("code", "plain"):
            raise NotebookError("embedded box source")
        value = _embedded_source(value)
    return _unicode(value) if mode in ("plain", "code") and "\\[" in value else value


def _digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]


def _summary(cell, reason):
    if reason.startswith("unsupported box "):
        reason = reason.removeprefix("unsupported box ").removesuffix("Box") or "expression"
    reason = re.sub(r" at offset \d+$", "", reason)
    return f"{reason} · SHA-256 {_digest(cell.content)}"


def _block(cell: Cell, math_inputs: bool, report=None, *, raw=False) -> str:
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
    if style == "Output" and r"\<\"" in cell.content:
        mode = "code"
    meanings = [] if mode == "math" else None
    try:
        value = _review(cell, mode, raw, meanings)
    except (NotebookError, RecursionError) as exc:
        path = ".".join(map(str, cell.path))
        if report is not None:
            report["fallbacks"].append({"path": path, "style": style, "reason": str(exc)})
        summary = "**" + _literal(f"{style or 'Cell'} · {_summary(cell, str(exc))}", "text") + "**"
        if raw:
            return summary + "\n\n" + _fence(cell.content)
        # A failed TeX rendering can still have a readable expression.
        if mode == "math" and "Graphics" not in cell.content:
            try:
                plain = _review(cell, "plain", False)
            except (NotebookError, RecursionError):
                pass
            else:
                if plain.strip() and len(plain) <= 4096:
                    return summary + "\n\n" + _fence(plain)
        return summary
    if mode == "code":
        return _fence(value)
    if mode == "math":
        block = f"$$\n{value}\n$$"
        if meanings:
            if not raw:
                # The first pass already read the underlying expressions.
                key = _digest("\x00".join(meanings))
                return block + f"\n\n<!-- expression {key} -->"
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


def _omitted(outputs, prints, messages):
    if outputs is False:
        return {"Output", "Print", "Message"}
    diagnostics = (("Print", prints), ("Message", messages))
    omitted = {style for style, enabled in diagnostics if not enabled}
    if outputs is None:
        omitted.add("Output")
    return omitted


def to_markdown(
    cells: Iterable[Cell],
    *,
    math_inputs: bool = False,
    include_outputs: bool = True,
    include_print: bool = True,
    include_messages: bool = True,
    destination: Path | None = None,
    assets: dict[Path, bytes] | None = None,
    report: dict | None = None,
    raw: bool = False,
    fingerprints: bool = True,
) -> str:
    """Render cells in order, summarizing unsupported boxes unless raw is set."""
    if report is not None:
        report.update(total=0, omitted=0, graphics=0, fallbacks=[])
    omitted = _omitted(include_outputs, include_print, include_messages)
    blocks = []
    for cell in cells:
        if report is not None:
            report["total"] += 1
        if cell.style in omitted:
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
        if graphic:
            block = f"**{graphic}**" if fingerprints else ""
            if raw or not fingerprints or assets is not None:
                block += ("\n\n" if block else "") + _fence(cell.content)
            blocks.append(block)
        else:
            blocks.append(_block(cell, math_inputs, report, raw=raw))
    if report is not None:
        report["rendered"] = report["total"] - report["omitted"] - len(report["fallbacks"])
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def diff_blocks(
    cells: Iterable[Cell],
    *,
    include_outputs=True,
    include_print=True,
    include_messages=True,
    fingerprints=True,
    raw=False,
    report=None,
) -> Iterable[str]:
    """Keep stable style labels without renumbering cells after an insertion."""
    omitted = _omitted(include_outputs, include_print, include_messages)
    if report is not None:
        report.update(total=0, omitted=0, graphics=0, fallbacks=[])
    separator = ""
    for cell in cells:
        if report is not None:
            report["total"] += 1
        if cell.style in omitted:
            if report is not None:
                report["omitted"] += 1
            continue
        try:
            graphic = _graphic(cell)
            if graphic:
                if report is not None:
                    report["graphics"] += 1
                value = graphic if fingerprints and not raw else cell.content
            else:
                value = _review(cell, "plain", raw)
        except (NotebookError, RecursionError) as exc:
            if report is not None:
                report["fallbacks"].append(
                    {"path": ".".join(map(str, cell.path)), "style": cell.style, "reason": str(exc)}
                )
            value = cell.content if raw else _summary(cell, str(exc))
        yield f"{separator}[{cell.style or 'Cell'}]\n{value}\n"
        separator = "\n"
    if report is not None:
        report["rendered"] = report["total"] - report["omitted"] - len(report["fallbacks"])


def to_diff(cells: Iterable[Cell], **options) -> str:
    """Return the Git review as a single string."""
    return "".join(diff_blocks(cells, **options))
