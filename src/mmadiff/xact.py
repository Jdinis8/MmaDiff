"""xAct display conventions, isolated from general notebook and math parsing."""

import re

from .notebook import NotebookError


def tensor_display(display):
    """Identify the two nested grids used for an indexed tensor."""
    return re.match(r"StyleBox\s*\[\s*GridBox\s*\[", display) and re.search(
        r",\s*StyleBox\s*\[\s*GridBox\s*\[", display
    )


def index_grid(cursor):
    return cursor.token == "StyleBox" and re.match(
        r"StyleBox\s*\[\s*GridBox\s*\[", cursor.source[cursor.pos : cursor.pos + 80]
    )


_INDEX_SYMBOL = r"(?:[a-zA-Z]|\\\[[a-zA-Z]+\])(?:[a-zA-Z0-9$]|\\\[[a-zA-Z]+\])*"


def tensor(expr: str, grid) -> str:
    """Translate simple xTensor slots, preserving the order of upper and lower indices."""
    # xAct wraps pattern indices in a type test. Keep the exact test in the
    # underlying expression and use the displayed pattern for its math label.
    expr = re.sub(
        r"PatternTest\[\s*Pattern\[(\w+),\s*Blank\[(?:Symbol)?\]\],\s*[\w\x60]+Q\]",
        r"\1",
        expr,
    )
    expr = re.sub(r"Pattern\[(\w+),\s*Blank\[\]\]", r"\1", expr)
    # xPert labels occupy one slot. Named characters such as \[Dagger]
    # belong to a symbol, even though they contain square brackets.
    expr = re.sub(r"(?:xAct\x60xTensor\x60)?LI\[\s*(\w+)\s*\]", r"\1", expr)
    expr = re.sub(r"-\s+", "-", expr)
    expr = re.sub(
        rf"\{{\s*(-?{_INDEX_SYMBOL}|-?\d+),\s*(-?)(?:\w+\x60)*{_INDEX_SYMBOL}\s*\}}",
        lambda m: ("-" if m[2] else "") + m[1].lstrip("-"),
        expr,
    )
    # Compound tensor heads (e.g. SymMult[...][...]) also end in an
    # index list. Validate that list against the two rows of the display.
    match = re.search(r"(?<!\\)\[((?:[^\\\[\]]|\\\[\w+\])*)\]\s*$", expr)
    if not match or not match.start():
        raise NotebookError("unsupported tensor")
    for token in ("StyleBox", "[", "GridBox", "["):
        grid.take(token)
    grid.take("{")
    grid.take("{")
    label = grid.render("math")
    grid.take(",")
    return slots_for_grid(grid, label, match[1].split(","))


def slots_for_grid(grid, result, slots=None):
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
    grid.finish()  # index grid
    grid.finish()  # index style
    grid.take("}")
    grid.take("}")
    grid.finish()  # outer grid
    if len(rows[0]) != len(rows[1]) or (slots is not None and len(slots) != len(rows[0])):
        raise NotebookError("inconsistent tensor slots")
    for i, upper in enumerate(rows[0]):
        lower = upper in ("", r"\,")
        if slots is not None:
            index = slots[i].strip()
            if not re.fullmatch(rf"-?(?:{_INDEX_SYMBOL}|[0-9]+)", index):
                raise NotebookError("unsupported tensor index")
            if lower != index.startswith("-"):
                raise NotebookError("inconsistent tensor index")
        label = rows[int(lower)][i]
        if label in ("", r"\,") or rows[int(not lower)][i] not in ("", r"\,"):
            raise NotebookError("inconsistent tensor index")
        result += ("{}_{" if lower else "{}^{") + label + "}"
    return result
