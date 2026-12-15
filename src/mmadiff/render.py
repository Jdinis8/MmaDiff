"""Convert common notebook boxes to plain text without evaluation."""

import hashlib
import re
from collections.abc import Iterable
from string import ascii_uppercase

from . import code
from .notebook import Cell, NotebookError, _Cursor, _tokens

_LIMITS = frozenset("∫∮∬∭∑∏∐")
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
    "OpenCurlyQuote": "‘",
    "CloseCurlyQuote": "’",
    "OpenCurlyDoubleQuote": "“",
    "CloseCurlyDoubleQuote": "”",
    "Dash": "–",
    "LongDash": "—",
    "Ellipsis": "…",
    "LeoSign": "♌",
    "LeftDoubleBracket": "〚",
    "RightDoubleBracket": "〛",
    "LeftFloor": "⌊",
    "RightFloor": "⌋",
    "LeftCeiling": "⌈",
    "RightCeiling": "⌉",
    "DoubleVerticalBar": "∥",
    "CurlyTheta": "ϑ",
    "CurlyPhi": "φ",
    "CurlyPi": "ϖ",
    "CurlyRho": "ϱ",
    "Equal": "==",
    "Infinity": "∞",
    "Integral": "∫",
    "ContourIntegral": "∮",
    "DoubleIntegral": "∬",
    "TripleIntegral": "∭",
    "Coproduct": "∐",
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
    "Cross": "×",
    "CenterDot": "·",
    "CircleTimes": "⊗",
    "CirclePlus": "⊕",
    "Proportional": "∝",
    "TildeEqual": "≃",
    "Congruent": "≡",
    "Prime": "′",
    "DoublePrime": "″",
    "DoubleDot": "¨",
    "TriplePrime": "‴",
    "Wedge": "∧",
    "EmptyDownTriangle": "▽",
    "Sqrt": "√",
    "Rule": "->",
    "RuleDelayed": ":>",
    "InvisibleTimes": " ",
    "InvisibleSpace": " ",
    "VeryThinSpace": " ",
}
for _name, _letter in {
    "AAcute": "á",
    "AGrave": "à",
    "AHat": "â",
    "ATilde": "ã",
    "CCedilla": "ç",
    "EAcute": "é",
    "EHat": "ê",
    "IAcute": "í",
    "NTilde": "ñ",
    "ODoubleDot": "ö",
    "ADoubleDot": "ä",
    "UDoubleDot": "ü",
    "OAcute": "ó",
    "OHat": "ô",
    "OTilde": "õ",
    "UAcute": "ú",
}.items():
    _CHARACTERS[_name] = _letter
    _CHARACTERS["Capital" + _name] = _letter.upper()
for _name, _letter in zip(_GREEK, "αβγδεζηθικλμνξπρστυϕχψω", strict=True):
    _CHARACTERS[_name.title()] = _letter
    _CHARACTERS["Capital" + _name.title()] = _letter.upper()

# Some mathematical alphabets use older Unicode symbols (e.g. ℒ and ℝ).
for _style, _alphabet in {
    "GothicCapital": "𝔄𝔅ℭ𝔇𝔈𝔉𝔊ℌℑ𝔍𝔎𝔏𝔐𝔑𝔒𝔓𝔔ℜ𝔖𝔗𝔘𝔙𝔚𝔛𝔜ℨ",
    "Gothic": "𝔞𝔟𝔠𝔡𝔢𝔣𝔤𝔥𝔦𝔧𝔨𝔩𝔪𝔫𝔬𝔭𝔮𝔯𝔰𝔱𝔲𝔳𝔴𝔵𝔶𝔷",
    "ScriptCapital": "𝒜ℬ𝒞𝒟ℰℱ𝒢ℋℐ𝒥𝒦ℒℳ𝒩𝒪𝒫𝒬ℛ𝒮𝒯𝒰𝒱𝒲𝒳𝒴𝒵",
    "Script": "𝒶𝒷𝒸𝒹ℯ𝒻ℊ𝒽𝒾𝒿𝓀𝓁𝓂𝓃ℴ𝓅𝓆𝓇𝓈𝓉𝓊𝓋𝓌𝓍𝓎𝓏",
    "DoubleStruckCapital": "𝔸𝔹ℂ𝔻𝔼𝔽𝔾ℍ𝕀𝕁𝕂𝕃𝕄ℕ𝕆ℙℚℝ𝕊𝕋𝕌𝕍𝕎𝕏𝕐ℤ",
    "DoubleStruck": "𝕒𝕓𝕔𝕕𝕖𝕗𝕘𝕙𝕚𝕛𝕜𝕝𝕞𝕟𝕠𝕡𝕢𝕣𝕤𝕥𝕦𝕧𝕨𝕩𝕪𝕫",
}.items():
    for _name, _letter in zip(ascii_uppercase, _alphabet, strict=True):
        _CHARACTERS[_style + _name] = _letter

_NAMED = re.compile(r"(?<!\\)\\\[([a-zA-Z]+)\]")


def _unicode(value):
    return _NAMED.sub(lambda match: _CHARACTERS.get(match[1], match[0]), value)


def _row_token(part):
    # Distinguish scalar multiplication from a vector cross product in code.
    if part == r"\[Times]":
        return "*"
    return _unicode(part) if part.startswith("\\[") else part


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
        if token in ("RowBox", "GridBox", "FractionBox"):
            # A graphic is only part of this expression. Keep its siblings.
            return None
        if token == "[" and previous in ("GraphicsBox", "Graphics3DBox"):
            return f"{previous} · SHA-256 {_digest(cell.content)}"
        previous = token
    return None


class _DerivativeOrder(str):
    """A derivative tag in a superscript distinguishes orders from powers."""


class _Grid(str):
    def __new__(cls, rows, raw):
        entries = ["{" + ", ".join(row) + "}" for row in rows]
        if not raw and len(rows) >= 3:
            text = "{\n  " + ",\n  ".join(entries) + "\n}"
        else:
            text = "{" + ", ".join(entries) + "}"
        grid = super().__new__(cls, text)
        grid.rows = rows
        return grid


class _Boxes(_Cursor):
    def __init__(self, source, *, raw=False, numbers=False):
        super().__init__(source)
        self.raw = raw
        self.numbers = numbers and not raw
        self.partials = []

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
        return _Grid(rows, self.raw)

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
            boxes = _Boxes(rest, raw=self.raw)
            parts.append(boxes.render(partial=False))
            self.partials.extend(boxes.partials)
            if not rest.startswith(r"\)", boxes.pos):
                raise NotebookError("unknown message content")
            body = rest[boxes.pos + 2 :]
        return f"{name}::{tag}: " + "".join(parts)

    def interpretation(self) -> str:
        display = self.argument()
        self.take(",")
        meaning = self.argument()
        fixed = False
        while self.token == ",":
            self.take(",")
            if re.sub(r"\s+", "", self.argument()) == "Editable->False":
                fixed = True
        self.take("]")
        if display == r'"\[Infinity]"' and meaning == "DirectedInfinity[1]":
            return meaning if self.raw else "∞"
        if (
            fixed
            and display.startswith(('"', "RowBox["))
            and re.fullmatch(r"[\w$`]+(?:\[[^\[\]]*\])?", meaning)
        ):
            return meaning
        if meaning.startswith(("SeriesData[", "SequenceForm[")) or display.startswith("StyleBox["):
            return meaning
        raise NotebookError("unsupported interpretation")

    def render(self, *, row=False, partial=True) -> str:
        start, head = self.pos, self.token
        count = len(self.partials)
        try:
            return self._render(row)
        except NotebookError as exc:
            if self.raw or not partial or not head.isidentifier():
                raise
            # Re-read only the failed call. Never guess where the next sibling starts.
            self.tokens = _tokens(self.source, start)
            self.token, self.pos = next(self.tokens)
            self.take(head)
            self.take("[")
            if self.token != "]":
                self.argument()
            end = self.finish()
            digest = _digest(self.source[start:end])
            del self.partials[count:]
            self.partials.append({"reason": str(exc), "digest": digest})
            return f"⟨{head.removesuffix('Box')} · SHA-256 {digest}⟩"

    def _render(self, row):
        head = self.token
        if not head:
            raise NotebookError("missing box")
        self.take(head)
        if head.startswith('"'):
            value = _string(head)
            return code.number(value) if self.numbers else value
        if head.startswith(r"\("):
            # Legacy notebooks also put individually escaped lines in BoxData lists.
            value = head[2:-2]
            if not self.raw and value.startswith(r"\(") and next(_tokens(value))[0] == value:
                value = value[2:-2]
            return value
        if head == "{":
            parts = []
            while self.token != "}":
                parts.append(self.render())
                if self.token != "}":
                    self.take(",")
            self.take("}")
            if not row:
                return "".join(parts)
            # Resolve named operators before row formatting so grouping is preserved.
            if not self.raw:
                if (
                    len(parts) == 2
                    and parts[0] == r"\[Piecewise]"
                    and isinstance(parts[1], _Grid)
                    and len(parts[1].rows[0]) == 2
                ):
                    cases = [f"  {value} if {condition}" for value, condition in parts[1].rows]
                    return "Piecewise[\n" + ",\n".join(cases) + "\n]"
                parts = [_row_token(part) for part in parts]
            return code.row(parts, raw=self.raw)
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
            if (
                not self.raw
                and tag == "Derivative"
                and re.fullmatch(r"\([0-9]+(?:,\s*[0-9]+)*\)", value)
            ):
                self.finish()
                return _DerivativeOrder(value)
            if tag not in ("Short", "DisplayForm", "FullForm") and not re.search(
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
            value = self.render(row=head == "RowBox", partial=False)
        elif head in ("SubsuperscriptBox", "UnderoverscriptBox"):
            base = self.render()
            self.take(",")
            lower = self.render()
            self.take(",")
            upper = self.render()
            symbol = _unicode(base)
            if not self.raw and symbol in _LIMITS:
                value = f"{symbol}[{lower} … {upper}]"
            elif (
                not self.raw
                and head == "SubsuperscriptBox"
                and symbol.isalpha()
                and _unicode(lower).isalnum()
                and _unicode(upper).isalnum()
            ):
                value = code.scripts(symbol, lower, upper)
            else:
                value = f"{head.removesuffix('Box')}[{base}, {lower}, {upper}]"
        elif head == "SqrtBox":
            arg = self.render()
            value = code.root(arg)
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
            if head == "FractionBox":
                value = code.fraction(a, b)
            elif head == "SuperscriptBox":
                if isinstance(b, _DerivativeOrder):
                    value = code.derivative(a, b[1:-1])
                elif not self.raw and re.fullmatch("′+|″|‴", mark := _unicode(b)):
                    value = code.prime(a, {"′′": "″", "′′′": "‴"}.get(mark, mark))
                else:
                    value = code.power(a, b)
            elif (
                not self.raw
                and head in ("UnderscriptBox", "SubscriptBox")
                and _unicode(a) in _LIMITS
            ):
                value = f"{_unicode(a)}[{b}]"
            elif (
                not self.raw
                and head == "SubscriptBox"
                and _unicode(a) in ("∂", "∇")
                and re.fullmatch(r"\w+(?:, *\w+)+", _unicode(b))
            ):
                value = f"{_unicode(a)}_{{{_unicode(b)}}}"
            elif head == "SubscriptBox" and not self.raw:
                value = code.subscript(_unicode(a), _unicode(b))
            elif head == "OverscriptBox" and not self.raw:
                value = code.overscript(_unicode(a), _unicode(b))
            else:
                value = f"{head.removesuffix('Box')}[{a}, {b}]"
        else:
            raise NotebookError(f"unsupported box {head}")
        self.take("]")
        return value


def _content(cell: Cell, raw: bool, partials) -> str:
    boxes = _Boxes(cell.content, raw=raw, numbers=cell.style in ("Code", "Input", "Output"))
    value = boxes.render(partial=False)
    partials.extend(boxes.partials)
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
            try:
                # Strip the outer literal delimiters and the box escape.
                boxes = _Boxes(box[4:-2])
                rendered = boxes.render(partial=False)
                if boxes.token or boxes.partials:
                    raise NotebookError("unsupported inline content")
            except NotebookError:
                rendered = f"⟨inline expression {_digest(box)}⟩"
            parts.append(rendered)
        start = pos + 2 + len(box)
    return "".join([*parts, value[start:]])


def _embedded_source(value, *, preserve_strings):
    """Summarize a box constructor inside code without losing the rest of the line."""
    parts = []
    start = 0
    # A quoted fragment may construct a box dynamically by string concatenation.
    strings = iter(re.finditer(r'"(?:[^"\\]|\\.)*"', value))
    quoted = next(strings, None) if preserve_strings else None
    search = 0
    while match := _BOX_SOURCE.search(value, search):
        while quoted and quoted.end() <= match.start():
            quoted = next(strings, None)
        if quoted and quoted.start() <= match.start():
            search = quoted.end()
            continue
        parts.append(value[start : match.start()])
        depth = 1
        for token, pos in _tokens(value, match.end()):
            if token == "[":
                depth += 1
            elif token == "]":
                depth -= 1
                if not depth:
                    break
        else:
            raise NotebookError("incomplete embedded box")
        start = search = pos + 1
        digest = _digest(value[match.start() : start])
        parts.append(f"⟨{match[1].removesuffix('Box')} {digest}⟩")
    return "".join([*parts, value[start:]])


def _review(cell, raw, partials):
    value = _content(cell, raw, partials)
    if raw:
        return value
    if r"\!\(\*" in value:
        value = _inline_boxes(value)
    if _BOX_SOURCE.search(value):
        value = _embedded_source(value, preserve_strings=cell.style in ("Input", "Code"))
    if "\\[" in value:
        value = _unicode(value)
    if cell.style in ("Input", "Code", "Output"):
        value = code.derivatives(value)
    return value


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


HEADINGS = ("Title", "Subtitle", "Section", "Subsection", "Subsubsection")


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
        report.update(total=0, omitted=0, graphics=0, fallbacks=[], partials=[])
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
                partials = []
                value = _review(cell, raw, partials)
                if report is not None and partials:
                    report["partials"].append(
                        {
                            "path": ".".join(map(str, cell.path)),
                            "style": cell.style,
                            "boxes": partials,
                        }
                    )
        except (NotebookError, RecursionError) as exc:
            if report is not None:
                report["fallbacks"].append(
                    {"path": ".".join(map(str, cell.path)), "style": cell.style, "reason": str(exc)}
                )
            value = cell.content if raw else _summary(cell, str(exc))
        joiner = " " if cell.style in HEADINGS else "\n"
        yield f"{separator}[{cell.style or 'Cell'}]{joiner}{value}\n"
        separator = "\n"
    if report is not None:
        report["rendered"] = report["total"] - report["omitted"] - len(report["fallbacks"])


def to_diff(cells: Iterable[Cell], **options) -> str:
    """Return the Git review as a single string."""
    return "".join(diff_blocks(cells, **options))
