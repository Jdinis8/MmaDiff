"""Read-only notebook corpus checks. Emit one JSON record per distinct input."""

import argparse
import hashlib
import json
import re
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import partial
from pathlib import Path

from mmadiff.notebook import Cell, parse_notebook
from mmadiff.render import to_diff
from mmadiff.sync import render_file

# Match constructors, not package functions like FlattenRowBox or BlockGridBox.
BOXES = re.compile(r"\b(?:RowBox|GridBox)\s*\[")


def outline(source):
    """Use Mathematica's optional cached outline only as an independent cross-check."""
    offset = source.rfind("(*NotebookFileOutline")
    if offset < 0:
        return None
    lines = source[offset:].splitlines()
    result = []
    for line in lines:
        line = line.lstrip()
        if not line.startswith("Cell[") or line.startswith("Cell[CellGroupData["):
            continue
        match = re.match(r'Cell\[\d+,\s*\d+,\s*\d+,\s*\d+,\s*[^,]+,\s*"([^"]+)"', line)
        if not match:
            return None
        result.append(match[1])
    return result or None


def verify(condition, message):
    if not condition:
        raise ValueError(message)


def check_insertion(cells, render, original):
    """Simulate a new first cell including the resulting change to all group paths."""
    note = Cell((1,), "Text", '"Review marker"')
    shifted = [replace(c, path=(c.path[0] + 1, *c.path[1:])) for c in cells]
    prefix = render([note]) + ("\n" if original else "")
    edited = render([note, *shifted])
    verify(edited == prefix + original, f"{render.__name__}: unrelated changes after insertion")


def check(path, *, edits=False):
    started = time.perf_counter()
    row = {"path": str(path), "bytes": path.stat().st_size}
    try:
        source = path.read_bytes().decode("utf-8-sig")
        expected = outline(source)
        cells = parse_notebook(source)
        del source
        styles = [cell.style for cell in cells]
        by_path = {".".join(map(str, c.path)): c for c in cells}
        verify(len(by_path) == len(cells), "duplicate cell path")
        row["cells"] = len(cells)
        row["outline"] = None if expected is None else expected == styles
        row["inputs"] = sum(s in ("Input", "Code") for s in styles)
        report = {}
        diff = to_diff(cells, report=report)
        verify(report["total"] == len(cells) and not report["omitted"], "cell count mismatch")
        offset = 0
        reasons = Counter()
        for item in report["fallbacks"]:
            cell = by_path[item["path"]]
            digest = hashlib.sha256(cell.content.encode()).hexdigest()[:16]
            offset = diff.find(digest, offset)
            verify(offset != -1, "missing fallback digest at " + item["path"])
            offset += len(digest)
            reasons[re.sub(" at offset [0-9]+$", "", item["reason"])] += 1
        row["fallbacks"] = len(report["fallbacks"])
        row["input_fallbacks"] = sum(
            item["style"] in ("Input", "Code") for item in report["fallbacks"]
        )
        row["partials"] = len(report["partials"])
        row["input_partials"] = sum(
            item["style"] in ("Input", "Code") for item in report["partials"]
        )
        for item in report["partials"]:
            for box in item["boxes"]:
                verify(box["digest"] in diff, "missing partial fingerprint at " + item["path"])
        row["reasons"] = dict(reasons)
        row["graphics"] = report["graphics"]
        row["diff"] = hashlib.sha256(diff.encode()).hexdigest()
        row["diff_boxes"] = len(BOXES.findall(diff))
        if edits and cells:
            check_insertion(cells, to_diff, diff)
        del diff
        if edits:
            verify(not row["diff_boxes"], "raw box in review")
        filtered = {}
        text = render_file(cells, report=filtered)
        row["text"] = hashlib.sha256(text.encode()).hexdigest()
        if edits:
            check_insertion(cells, render_file, text)
            verify(not BOXES.search(text), "raw box in text export")
        omitted = sum(s in ("Output", "Print", "Message") for s in styles)
        verify(filtered["omitted"] == omitted, "output filter mismatch")
        verify(row["outline"] is not False, "saved outline disagrees with cell order or styles")
    except (OSError, ValueError, RecursionError) as exc:
        row["error"] = f"{type(exc).__name__}: {exc}"
    row["seconds"] = round(time.perf_counter() - started, 3)
    return row


def notebooks(paths):
    seen = set()
    for root in paths:
        for path in sorted(root.rglob("*.nb")) if root.is_dir() else [root]:
            if path.name.startswith("._") or path.is_symlink():
                continue
            digest = hashlib.sha256(path.read_bytes()).digest()
            if digest not in seen:
                seen.add(digest)
                yield path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", type=Path)
    parser.add_argument("--files-from", type=Path, help="One input path per line")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--edits", action="store_true", help="Check insertion diff stability")
    args = parser.parse_args()
    paths = args.paths
    if args.files_from:
        paths.extend(Path(line) for line in args.files_from.read_text().splitlines() if line)
    files = list(notebooks(paths))
    if not files:
        parser.error("No notebooks found")
    failures = 0
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for row in pool.map(partial(check, edits=args.edits), files):
            print(json.dumps(row), flush=True)
            failures += int("error" in row)
    print(f"{len(files)} distinct notebooks, {failures} failures", file=sys.stderr)
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
