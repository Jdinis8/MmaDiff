"""Convert common notebook boxes to plain text without evaluation."""

import hashlib
import re
from collections.abc import Iterable

from . import code
from .notebook import Cell, NotebookError, _Cursor, _tokens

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

_NAMED = re.compile(r"(?<!\\)\\\[([a-zA-Z]+)\]")


def _unicode(value):
    return _NAMED.sub(lambda match: _CHARACTERS.get(match[1], match[0]), value)


def _string(token: str) -> str:
    value = re.sub(r"\\\r?\n[ \t]*", "", token[1:-1])
    value = re.sub(r'\\([nrt"\\<>])', lambda m: _ESCAPES[m[1]], value)
    return value.replace(r"\[IndentingNewLine]", "\n")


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
    def grid(self):
        rows = []
        self.take("{")
        while self.token != "}":
            self.take("{")
            row = []
            while self.token != "}":
                row.append(self.render())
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
            parts.append(boxes.render())
            if not rest.startswith(r"\)", boxes.pos):
                raise NotebookError("unknown message content")
            body = rest[boxes.pos + 2 :]
        return f"{name}::{tag}: " + "".join(parts)

    def interpretation(self) -> str:
        display = self.argument()
        self.take(",")
        meaning = self.argument()
        self.finish()
        if meaning.startswith(("SeriesData[", "SequenceForm[")) or display.startswith("StyleBox["):
            return meaning
        raise NotebookError("unsupported interpretation")

    def render(self, *, row=False) -> str:
        head = self.token
        if not head:
            raise NotebookError("missing box")
        self.take(head)
        if head.startswith('"'):
            return _string(head)
        if head == "{":
            parts = []
            while self.token != "}":
                parts.append(self.render())
                if self.token != "}":
                    self.take(",")
            self.take("}")
            return code.row(parts) if row else "".join(parts)
        self.take("[")
        if head == "GridBox":
            return self.grid()
        if head == "TemplateBox" and '"OutputSizeLimitTemplate"' in self.source:
            raise NotebookError("Mathematica shortened this output")
        if head == "TemplateBox":
            return self.message()
        if head == "TagBox":
            value = self.render()
            self.take(",")
            tag = self.argument()
            if tag not in ("Short", "DisplayForm") and not re.search(
                r"\b(?:MatrixForm|TableForm|Grid)\b", tag
            ):
                raise NotebookError("unsupported TagBox")
            self.finish()
            return value
        if head == "InterpretationBox":
            return self.interpretation()
        if head in ("Cell", "StyleBox", "FormBox", "AdjustmentBox", "ButtonBox"):
            value = self.render()
            self.finish()
            return value
        if head in ("BoxData", "TextData", "RowBox"):
            value = self.render(row=head == "RowBox")
        elif head in ("SubsuperscriptBox", "UnderoverscriptBox"):
            base = self.render()
            self.take(",")
            lower = self.render()
            self.take(",")
            upper = self.render()
            value = f"{head.removesuffix('Box')}[{base}, {lower}, {upper}]"
        elif head == "SqrtBox":
            arg = self.render()
            value = f"Sqrt[{arg}]"
        elif head in (
            "FractionBox",
            "SuperscriptBox",
            "SubscriptBox",
            "OverscriptBox",
            "UnderscriptBox",
        ):
            a = self.render()
            self.take(",")
            b = self.render()
            if head == "SuperscriptBox" and self.token == ",":
                self.take(",")
                if re.sub(r"\s+", "", self.argument()) not in (
                    "MultilineFunction->None",
                    "Rule[MultilineFunction,None]",
                ):
                    raise NotebookError("unsupported superscript option")
            if head == "SuperscriptBox" and b == r"\[Prime]":
                value = a + "'"
            elif head == "FractionBox":
                value = code.fraction(a, b)
            elif head == "SuperscriptBox":
                value = code.power(a, b)
            else:
                value = f"{head.removesuffix('Box')}[{a}, {b}]"
        else:
            raise NotebookError(f"unsupported box {head}")
        self.take("]")
        return value


def _content(cell: Cell) -> str:
    # Older front ends serialize literal boxes between escaped parentheses.
    legacy = re.fullmatch(r"BoxData\[\s*\\\((.*)\\\)\s*\]", cell.content, re.DOTALL)
    if legacy:
        return legacy[1]
    boxes = _Boxes(cell.content)
    value = boxes.render()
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


def _review(cell, raw):
    value = _content(cell)
    if raw:
        return value
    if r"\!\(\*" in value:
        value = _inline_boxes(value)
    if _BOX_SOURCE.search(value):
        value = _embedded_source(value)
    return _unicode(value) if "\\[" in value else value


def _digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]


def _summary(cell, reason):
    if reason.startswith("unsupported box "):
        reason = reason.removeprefix("unsupported box ").removesuffix("Box") or "expression"
    reason = re.sub(r" at offset \d+$", "", reason)
    return f"{reason} · SHA-256 {_digest(cell.content)}"


def _omitted(outputs, prints, messages):
    if outputs is False:
        return {"Output", "Print", "Message"}
    diagnostics = (("Print", prints), ("Message", messages))
    omitted = {style for style, enabled in diagnostics if not enabled}
    if outputs is None:
        omitted.add("Output")
    return omitted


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
                value = _review(cell, raw)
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
