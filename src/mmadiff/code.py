"""Format Wolfram boxes using their grouping, without evaluating the input."""

import re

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


def fraction(a, b):
    return _Expression(f"{_operand(a, _PRODUCT)} / {_operand(b, _PRODUCT + 1)}", _PRODUCT)


def power(a, b):
    return _Expression(f"{_operand(a, _ATOM)}^{_operand(b, _POWER)}", _POWER)


def row(parts):
    if len(parts) < 2:
        return parts[0] if parts else ""
    out = []
    depth = 0
    strength = _ATOM
    for i, part in enumerate(parts):
        left = parts[i - 1] if i else ""
        right = parts[i + 1] if i + 1 < len(parts) else ""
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
                out.append(f" {part} ")
        elif isinstance(part, _Expression):
            # Right operands of division and subtraction need grouping at equal strength.
            minimum = max(
                _LEVEL.get(left, 0) + int(left in ("/", "-")),
                _LEVEL.get(right, 0) + int(right == "^"),
            )
            out.append(_operand(part, minimum))
        else:
            out.append(part)
        if part in ("[", "{", "("):
            depth += 1
    return _Expression("".join(out), strength)
