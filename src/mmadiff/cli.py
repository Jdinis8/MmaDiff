"""Command-line interface for MmaDiff."""

import argparse
import json
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from . import __version__, repository
from .notebook import NotebookError, parse_notebook, read_notebook
from .preferences import preferences
from .render import diff_blocks
from .sync import export, render_file, sync


def _textconv(path: Path, options: dict) -> None:
    """Git supplies a working file or a temporary blob, possibly without a suffix."""
    raw = path.read_bytes()
    try:
        cells = parse_notebook(raw.decode("utf-8-sig"))
    except (UnicodeError, NotebookError):
        # An incomplete save or a non-notebook .nb should never block git diff.
        sys.stdout.buffer.write(raw)
    else:
        del raw
        for block in diff_blocks(cells, **options):
            sys.stdout.buffer.write(block.encode("utf-8"))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="mmadiff",
        description="Review Mathematica notebook changes in Git without Mathematica.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command")
    diff = commands.add_parser(
        "diff", help="Review notebook changes in the latest or a named commit"
    )
    diff.add_argument("commit", nargs="?", default="HEAD", help="Git commit (default HEAD)")
    init = commands.add_parser(
        "init", help="Enable Git diffs locally or install the GitHub workflow"
    )
    init.add_argument(
        "--github", action="store_true", help="Write only .github/workflows/markdown.yml"
    )
    mirror = commands.add_parser("sync", help="Mirror tracked notebooks as text")
    mirror.add_argument("--markdown", action="store_true", help="Also generate Markdown")
    mirror.add_argument("--output-dir", help="Relative destination directory")
    mirror.add_argument(
        "--exclude", action="append", default=[], help="Skip a path glob (repeatable)"
    )
    inspect = commands.add_parser("inspect", help="List cells in notebook order")
    inspect.add_argument("notebook", help="Path to a text-format .nb file")
    inspect.add_argument("--json", action="store_true", help="Include full cell source as JSON")
    convert = commands.add_parser("convert", help="Write plain text or Markdown")
    convert.add_argument("--markdown", action="store_true", help="Render Markdown instead of text")
    convert.add_argument("notebook", help="Path to a text-format .nb file")
    convert.add_argument("-o", "--output", type=Path, help="Write a .txt or .md file")
    convert.add_argument("--graphics", action="store_true", help="Export SVG figures with -o")
    convert.add_argument("--report", action="store_true", help="Write a JSON report to stderr")
    convert.add_argument("--math-inputs", action="store_true", help="Show inputs as LaTeX")
    textconv = commands.add_parser("textconv", help="Print a plain-text view for Git diffs")
    textconv.add_argument("notebook", help="Path supplied by Git")
    for command in (convert, mirror, textconv, diff):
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
    if args.command == "convert" and args.graphics and not args.output:
        convert.error("--graphics requires -o FILE.md")
    try:
        if args.command == "init":
            print(repository.initialize(args.github))
            return 0
        if args.command == "diff":
            flags = [
                flag
                for flag, enabled in (
                    ("--no-fingerprints", args.no_fingerprints),
                    ("--no-outputs", args.no_outputs),
                    ("--raw", args.raw),
                )
                if enabled
            ]
            repository.show(args.commit, flags)
            return 0
        if args.command != "inspect":
            options = preferences()
            options["raw"] = args.raw
            if args.no_outputs:
                options["include_outputs"] = False
            if args.no_fingerprints:
                options["fingerprints"] = False
            if args.command == "sync":
                changed = sync(
                    output=args.output_dir, markdown=args.markdown, exclude=args.exclude, **options
                )
                print(f"Generated files changed: {changed}")
                return 0
            if args.command == "textconv":
                options.pop("math_inputs")
                _textconv(Path(args.notebook), options)
                return 0
        cells = read_notebook(args.notebook)
        if args.command == "convert":
            suffix = ".md" if args.markdown or args.math_inputs else ".txt"
            if args.output:
                if suffix == ".md" and args.output.suffix != ".md":
                    convert.error("--markdown and --math-inputs require a .md output path")
                suffix = args.output.suffix
            report = {} if args.report else None
            options["math_inputs"] |= args.math_inputs
            options["report"] = report
            if args.output:
                export(cells, args.output, graphics=args.graphics, **options)
            else:
                sys.stdout.buffer.write(render_file(cells, suffix, **options).encode("utf-8"))
            if report is not None:
                print(json.dumps(report, indent=2), file=sys.stderr)
            return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(f"{getattr(args, 'notebook', args.command)}: {exc}")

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
