"""Read notebook structure while keeping cell contents as Wolfram source."""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Cell:
    path: tuple[int, ...]
    style: str | None
    content: str


class NotebookError(ValueError):
    """Malformed or unsupported notebook structure."""


# Strings and nested comments can contain arbitrary delimiters.
_TOKEN = re.compile(
    r'\\[()]|\(\*|"[^"\\]*(?:\\.[^"\\]*)*"|\\\r?\n|\s+|[a-zA-Z0-9$]+|<\||\|>|.', re.DOTALL
)
_BOX_TOKEN = re.compile(r'\\[()]|"[^"\\]*(?:\\.[^"\\]*)*"|\\.', re.DOTALL)
_COMMENT = re.compile(r"\(\*|\*\)")
_PAIRS = {"[": "]", "{": "}", "(": ")", "<|": "|>"}


def _tokens(source: str, start: int = 0) -> Iterator[tuple[str, int]]:
    while True:
        for match in _TOKEN.finditer(source, start):
            token = match[0]
            # Literal boxes can show unmatched delimiters or a star after an opening
            # parenthesis. Only escaped parentheses delimit nested boxes.
            if token == r"\(":
                depth = 1
                for part in _BOX_TOKEN.finditer(source, match.end()):
                    if part[0] == r"\(":
                        depth += 1
                    elif part[0] == r"\)":
                        depth -= 1
                        if depth == 0:
                            break
                else:
                    raise NotebookError(f"Unclosed literal box at offset {match.start()}")
                yield source[match.start() : part.end()], match.start()
                start = part.end()
                break
            if token == "(*":
                depth = 1
                for marker in _COMMENT.finditer(source, match.end()):
                    depth += 1 if marker[0] == "(*" else -1
                    if depth == 0:
                        break
                else:
                    raise NotebookError(f"Unclosed comment at offset {match.start()}")
                # Restart after the comment. Its body may contain unmatched quotes.
                start = marker.end()
                break
            if token == '"':
                raise NotebookError(f"Unclosed string at offset {match.start()}")
            if not token.isspace() and token not in ("\\\n", "\\\r\n"):
                yield token, match.start()
        else:
            break
    yield "", len(source)


class _Cursor:
    def __init__(self, source: str):
        self.source = source
        self.tokens = _tokens(source)
        self.token, self.pos = next(self.tokens)

    def take(self, expected: str):
        if self.token != expected:
            raise NotebookError(f"Expected {expected!r} at offset {self.pos}")
        self.token, self.pos = next(self.tokens)

    def argument(self) -> str:
        """Consume one argument, ignoring commas inside balanced expressions."""
        start = end = self.pos
        stack = []
        token, pos = self.token, self.pos
        while token and (stack or token not in (",", "]")):
            if token in _PAIRS:
                stack.append(_PAIRS[token])
            elif token in ("]", "}", ")", "|>") and (not stack or stack.pop() != token):
                raise NotebookError(f"Unexpected {token!r} at offset {pos}")
            end = pos + len(token)
            token, pos = next(self.tokens)
        self.token, self.pos = token, pos
        if stack or start == end:
            raise NotebookError(f"Incomplete argument at offset {self.pos}")
        return self.source[start:end]

    def finish(self) -> int:
        """Skip any remaining arguments, such as window and style options."""
        while self.token == ",":
            self.take(",")
            self.argument()
        end = self.pos + 1
        self.take("]")
        return end


class _Reader(_Cursor):
    def __init__(self, source: str):
        super().__init__(source)
        self.cells = []

    def cell_list(self, parent: tuple[int, ...]):
        self.take("{")
        index = 1
        while self.token != "}":
            path = (*parent, index)
            if self.token == "TemplateSlot":
                # Keep the entire placeholder, including its unevaluated default cells.
                start = self.pos
                self.take("TemplateSlot")
                self.take("[")
                self.argument()
                end = self.finish()
                self.cells.append(Cell(path, None, self.source[start:end]))
            else:
                self.cell(path)
            if self.token != "}":
                self.take(",")
                if self.token == "}":
                    raise NotebookError(f"Expected a cell at offset {self.pos}")
                index += 1
        self.take("}")

    def cell(self, path: tuple[int, ...]):
        self.take("Cell")
        self.take("[")
        if self.token == "CellGroupData":
            self.take("CellGroupData")
            self.take("[")
            self.cell_list(path)
            self.finish()
        else:
            content = self.argument()
            style = None
            if self.token == ",":
                self.take(",")
                first = self.token
                if self.argument() == first and first.startswith('"'):
                    style = first[1:-1]
            self.cells.append(Cell(path, style, content))
        self.finish()


def parse_notebook(source: str) -> list[Cell]:
    """Extract document cells in order, with one-based paths through groups."""
    if "\r" in source:
        source = source.replace("\r\n", "\n").replace("\r", "\n")
    reader = _Reader(source)
    reader.take("Notebook")
    reader.take("[")
    try:
        reader.cell_list(())
    except RecursionError as exc:
        raise NotebookError("Cell groups nested too deeply") from exc
    reader.finish()
    if reader.token:
        raise NotebookError(f"Unexpected trailing content at offset {reader.pos}")
    return reader.cells


def read_notebook(path: str | Path) -> list[Cell]:
    return parse_notebook(Path(path).read_text(encoding="utf-8-sig"))
