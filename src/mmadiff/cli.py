"""Command-line interface for MmaDiff."""

import argparse
import json
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from . import __version__
from .notebook import NotebookError, parse_notebook, read_notebook
from .render import to_diff, to_markdown
from .sync import sync


def _textconv(path: Path, include_outputs: bool) -> None:
    """Git supplies a working file or a temporary blob, possibly without a suffix."""
    raw = path.read_bytes()
    try:
        cells = parse_notebook(raw.decode("utf-8-sig"))
    except (UnicodeError, NotebookError):
        # An incomplete save or a non-notebook .nb should never block git diff.
        sys.stdout.buffer.write(raw)
    else:
        sys.stdout.buffer.write(to_diff(cells, include_outputs=include_outputs).encode("utf-8"))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="mmadiff",
        description="Review Mathematica notebook changes in Git without Mathematica.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("sync", help="Mirror tracked notebooks into markdown/ from the repo root")
    inspect = commands.add_parser("inspect", help="List cells in notebook order")
    inspect.add_argument("notebook", help="Path to a text-format .nb file")
    inspect.add_argument("--json", action="store_true", help="Include full cell source as JSON")
    convert = commands.add_parser("convert", help="Write Markdown to standard output")
    convert.add_argument("notebook", help="Path to a text-format .nb file")
    convert.add_argument("--math-inputs", action="store_true", help="Show inputs as LaTeX")
    textconv = commands.add_parser("textconv", help="Print a plain-text view for Git diffs")
    textconv.add_argument("notebook", help="Path supplied by Git")
    for command in (convert, textconv):
        command.add_argument(
            "--no-outputs", action="store_true", help="Omit output, print and messages"
        )
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0
    if args.command == "sync":
        try:
            changed = sync()
        except (OSError, ValueError, subprocess.CalledProcessError) as exc:
            parser.error(str(exc))
        print(f"Markdown files changed: {changed}")
        return 0

    try:
        if args.command == "textconv":
            _textconv(Path(args.notebook), include_outputs=not args.no_outputs)
            return 0
        cells = read_notebook(args.notebook)
    except (OSError, UnicodeError, NotebookError) as exc:
        parser.error(f"{args.notebook}: {exc}")

    if args.command == "convert":
        markdown = to_markdown(
            cells, math_inputs=args.math_inputs, include_outputs=not args.no_outputs
        )
        sys.stdout.write(markdown)
    elif args.json:
        print(json.dumps([asdict(cell) for cell in cells], indent=2))
    else:
        print(f"{len(cells)} cells")
        for cell in cells:
            path = ".".join(map(str, cell.path))
            preview = " ".join(cell.content.split())
            if len(preview) > 72:
                preview = preview[:69] + "..."
            print(f"{path:<12} {cell.style or '-':<16} {preview}")
    return 0
