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
from .sync import export, sync


def _textconv(path: Path, include_outputs: bool, fingerprints: bool, show_raw: bool) -> None:
    """Git supplies a working file or a temporary blob, possibly without a suffix."""
    raw = path.read_bytes()
    try:
        cells = parse_notebook(raw.decode("utf-8-sig"))
    except (UnicodeError, NotebookError):
        # An incomplete save or a non-notebook .nb should never block git diff.
        sys.stdout.buffer.write(raw)
    else:
        sys.stdout.buffer.write(
            to_diff(
                cells, include_outputs=include_outputs, fingerprints=fingerprints, raw=show_raw
            ).encode("utf-8")
        )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="mmadiff",
        description="Review Mathematica notebook changes in Git without Mathematica.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command")
    mirror = commands.add_parser("sync", help="Mirror tracked notebooks into Markdown")
    mirror.add_argument("--output-dir", default="markdown", help="Relative destination directory")
    mirror.add_argument(
        "--exclude", action="append", default=[], help="Skip a path glob (repeatable)"
    )
    inspect = commands.add_parser("inspect", help="List cells in notebook order")
    inspect.add_argument("notebook", help="Path to a text-format .nb file")
    inspect.add_argument("--json", action="store_true", help="Include full cell source as JSON")
    convert = commands.add_parser("convert", help="Write Markdown to standard output")
    convert.add_argument("notebook", help="Path to a text-format .nb file")
    convert.add_argument("-o", "--output", type=Path, help="Write a .md file")
    convert.add_argument("--graphics", action="store_true", help="Export SVG figures with -o")
    convert.add_argument("--report", action="store_true", help="Write a JSON report to stderr")
    convert.add_argument("--math-inputs", action="store_true", help="Show inputs as LaTeX")
    textconv = commands.add_parser("textconv", help="Print a plain-text view for Git diffs")
    textconv.add_argument("notebook", help="Path supplied by Git")
    for command in (convert, mirror, textconv):
        command.add_argument(
            "--raw", action="store_true", help="Show source for unsupported cells and graphics"
        )
        command.add_argument(
            "--no-fingerprints",
            action="store_true",
            help="Keep full graphic source instead of hashes",
        )
        command.add_argument(
            "--no-outputs", action="store_true", help="Omit output, print and messages"
        )
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0
    if args.command == "sync":
        try:
            changed = sync(
                output=args.output_dir,
                raw=args.raw,
                exclude=args.exclude,
                include_outputs=not args.no_outputs,
                fingerprints=not args.no_fingerprints,
            )
        except (OSError, ValueError, subprocess.CalledProcessError) as exc:
            parser.error(str(exc))
        print(f"Markdown files changed: {changed}")
        return 0
    if args.command == "convert" and args.graphics and not args.output:
        convert.error("--graphics requires -o FILE.md")

    try:
        if args.command == "textconv":
            _textconv(Path(args.notebook), not args.no_outputs, not args.no_fingerprints, args.raw)
            return 0
        cells = read_notebook(args.notebook)
        if args.command == "convert":
            report = {} if args.report else None
            options = {
                "math_inputs": args.math_inputs,
                "include_outputs": not args.no_outputs,
                "fingerprints": not args.no_fingerprints,
                "report": report,
                "raw": args.raw,
            }
            if args.output:
                export(cells, args.output, graphics=args.graphics, **options)
            else:
                sys.stdout.write(to_markdown(cells, **options))
            if report is not None:
                print(json.dumps(report, indent=2), file=sys.stderr)
            return 0
    except (OSError, ValueError) as exc:
        parser.error(f"{args.notebook}: {exc}")

    if args.json:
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
