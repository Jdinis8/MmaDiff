"""Format Wolfram boxes using their grouping, without evaluating the input."""

import re
import unicodedata

from .notebook import NotebookError, _tokens

# Only remove parentheses when the surrounding operators are understood.
_SUM, _PRODUCT, _POWER, _ATOM = 30, 40, 50, 60
_LEVEL = {
    ";": 1,
    ",": 2,
    "=": 5,
    ":=": 5,
    "->": 10,
    ":>": 10,
    "/.": 8,
    "==": 20,
    "!=": 20,
    "<": 20,
    ">": 20,
    "<=": 20,
    ">=": 20,
    "+": _SUM,
    "-": _SUM,
    "*": _PRODUCT,
    "/": _PRODUCT,
    " ": _PRODUCT,
    "^": _POWER,
    "×": _PRODUCT,
    "·": _PRODUCT,
    "⊗": _PRODUCT,
    "∧": _PRODUCT,
    "⊕": _SUM,
    "∝": 20,
    "≃": 20,
    "≡": 20,
}


class _Expression(str):
    """A rendered subexpression with its outermost binding strength."""

    def __new__(cls, value, level):
        result = super().__new__(cls, value)
        result.level = level
        return result


def _operand(value, level):
    if isinstance(value, _Expression):
        strength = value.level
    elif re.fullmatch(r"(?:[\w$]+|\\\[\w+\]|\d+\.\d*)", value):
        strength = _ATOM
    else:
        strength = 0
    return f"({value})" if strength < level else value


_MACHINE = re.compile(r"([0-9]+\.[0-9]*|\.[0-9]+)`(\*\^[+-]?[0-9]+)?")


def number(value):
    # A short decimal already implies machine precision. Never round, shorten
    # significant digits, or remove explicit precision or accuracy annotations.
    if "`" in value and (match := _MACHINE.fullmatch(value)) and len(match[1]) <= 16:
        return match[1] + (match[2] or "")
    return value


def fraction(a, b):
    # Preserve both sides of a nested fraction, with space around the outer division.
    separator = " / " if isinstance(a, _Fraction) and isinstance(b, _Fraction) else "/"
    return _Fraction(_operand(a, _PRODUCT + 1) + separator + _operand(b, _PRODUCT + 1), _PRODUCT)


class _Fraction(_Expression):
    """Distinguish a nested quotient from other products."""


def root(value):
    return _Expression(f"Sqrt[{value}]", _ATOM)


def power(a, b):
    return _Expression(f"{_operand(a, _ATOM)}^{_operand(b, _POWER)}", _POWER)


_SUBSCRIPT_DIGITS = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


def scripts(base, lower, upper):
    """Keep both script positions explicit without inferring tensor semantics."""
    return _Expression(f"{base}_{{{lower}}}^{{{upper}}}", _POWER)


def subscript(base, index):
    # Keep explicit notation for compound or nested indices.
    if (base in ("∂", "∇") or base.isalpha()) and index.isalnum():
        if index.isascii() and index.isdigit():
            return _Expression(base + index.translate(_SUBSCRIPT_DIGITS), _ATOM)
        return _Expression(f"{base}_{index}", _ATOM)
    return f"Subscript[{base}, {index}]"


_ACCENTS = {
    ".": "\u0307",
    "˙": "\u0307",
    "¨": "\u0308",
    "..": "\u0308",
    "^": "\u0302",
    "→": "\u20d7",
    "←": "\u20d6",
}


def overscript(base, mark):
    if len(base) == 1 and base.isalpha() and mark in _ACCENTS:
        return _Expression(unicodedata.normalize("NFC", base + _ACCENTS[mark]), _ATOM)
    return f"Overscript[{base}, {mark}]"


_PRIMES = {"1": "′", "2": "″", "3": "‴"}
_SUPERSCRIPT = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def derivative(base, orders):
    order = "".join(orders.split())
    mark = _PRIMES.get(order, f"⁽{order.translate(_SUPERSCRIPT)}⁾")
    return prime(base, mark)


_DERIVATIVE = re.compile(
    r"(?<![\w$`])Derivative\[([0-9]+(?:,\s*[0-9]+)*)\]\[([^\W\d_](?:[^\W_]|\$)*)\]"
)


def derivatives(value):
    """Abbreviate literal derivatives of named functions outside strings and comments."""
    if "Derivative[" not in value:
        return value
    # The notebook tokenizer skips nested comments and keeps quoted strings intact.
    try:
        starts = {pos for token, pos in _tokens(value) if token == "Derivative"}
    except NotebookError:
        return value
    return _DERIVATIVE.sub(lambda m: derivative(m[2], m[1]) if m.start() in starts else m[0], value)


def prime(base, mark):
    if len(mark) > 1 and set(mark) == {"′"}:
        return derivative(base, str(len(mark)))
    return _Expression(_operand(base, _ATOM) + mark, _ATOM)


def _comments(parts):
    """Treat a balanced comment as one unit, including nested comments."""
    result = []
    depth = 0
    for i, part in enumerate(parts):
        if part == "(*":
            if not depth:
                start = i
            depth += 1
        elif depth and part == "*)":
            depth -= 1
            if not depth:
                body = "".join(parts[start + 1 : i]).strip(" ")
                result.append(f"(* {body} *)")
        elif not depth:
            result.append(part)
    return parts if depth else result


def _spacing(parts):
    """Normalize operator padding but retain implicit multiplication."""
    result = []
    for part in parts:
        if part and not part.strip(" \t"):
            if result and result[-1] != " ":
                result.append(" ")
            continue
        if result and result[-1] == " ":
            left = result[-2]
            if (
                part in _LEVEL
                or left in _LEVEL
                or left in ("[", "(", "{", "\n")
                or part in ("]", ")", "}", "\n")
            ):
                result.pop()
        result.append(part)
    if result and result[-1] == " ":
        result.pop()
    return result


def row(parts, *, raw=False):
    if "(*" in parts:
        parts = _comments(parts)
    if not raw and len(parts) > 1:
        parts = _spacing(parts)
    if len(parts) < 2:
        return parts[0] if parts else ""
    breaks = _breaks(parts)
    out = []
    depth = 0
    strength = _ATOM
    for i, part in enumerate(parts):
        left = parts[i - 1] if i else ""
        right = parts[i + 1] if i + 1 < len(parts) else ""
        if (
            out
            and (part.startswith("(*") or left.endswith("*)"))
            and not out[-1].endswith((" ", "\n"))
            and not part.startswith((" ", "\n", ",", ";"))
        ):
            out.append(" ")
        if part in ("]", "}", ")"):
            depth = max(0, depth - 1)
        if part == "\n":
            out.append("\n" + "  " * depth)
        elif part in _LEVEL:
            unary = part in ("+", "-") and (not left or left in _LEVEL or left in ("[", "{", "("))
            if not depth:
                strength = min(strength, _LEVEL[part])
            if part in ("^", " ") or unary:
                out.append(part)
            elif part in (";", ","):
                out.append(part + (" " if right and right != "\n" else ""))
            else:
                pad = "" if i - 1 in breaks else " "
                out.append(f"{pad}{part} ")
        elif isinstance(part, _Expression):
            # Right operands of division and subtraction need grouping at equal strength.
            minimum = max(
                _LEVEL.get(left, 0) + int(left in ("/", "-")),
                _LEVEL.get(right, 0) + int(right == "^"),
            )
            out.append(_operand(part, minimum))
        else:
            out.append(part)
        if i in breaks:
            out[-1] = out[-1].rstrip() + "\n" + "  " * (depth + 1)
        if part in ("[", "{", "("):
            depth += 1
    return _Expression("".join(out), strength)


def _breaks(parts):
    """Only break at actual RowBox operators, never inside strings or numbers."""
    if "\n" in parts:
        return set()
    candidates = []
    depth = 0
    for i, part in enumerate(parts[:-1]):
        if part in ("[", "(", "{", r"\{"):
            depth += 1
        elif part in ("]", ")", "}", r"\}"):
            depth = max(0, depth - 1)
        elif part in (";", ",", "+", "-") and i:
            if parts[i - 1] in _LEVEL or parts[i - 1] in ("(", "[", "{", r"\{"):
                continue
            candidates.append((depth, i))
    if not candidates:
        return set()
    min_depth = min(candidates)[0]
    # Only structural edits should affect wrapping. Keep a sign with its term.
    outer = [i for level, i in candidates if level == min_depth]
    for operators, minimum in ((";", 2), (",", 4), ("+-", 4)):
        positions = {i for i in outer if parts[i] in operators}
        if positions:
            if len(positions) < minimum:
                return set()
            return {i - 1 for i in positions} if operators == "+-" else positions
    return set()
