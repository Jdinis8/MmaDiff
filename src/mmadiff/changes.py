"""Notebook-aware Git hunk labels and conservative move hints."""

import json
import os
import re
import subprocess
import tempfile
from bisect import bisect_left
from collections import Counter, defaultdict, deque
from difflib import SequenceMatcher, unified_diff
from pathlib import Path

from .notebook import read_notebook
from .render import HEADINGS, diff_blocks
from .sync import TEXT_MARKER

SECTION_PATTERN = r"^(\[(" + "|".join(HEADINGS) + r")\] .*)$"
_INDEX = re.compile(rb"index ([0-9a-f]{12,64})\.\.([0-9a-f]{12,64})(?: |$)")
_CELL = re.compile(r"\n\n(?=\[[\w ]+\](?: |\n))")


def _in_order(positions):
    """Indices of a longest increasing subsequence, in O(n log n) time."""
    tails, indices, previous = [], [], []
    for i, pos in enumerate(positions):
        k = bisect_left(tails, pos)
        previous.append(indices[k - 1] if k else None)
        if k == len(tails):
            tails.append(pos)
            indices.append(i)
        else:
            tails[k], indices[k] = pos, i
    stable = set()
    i = indices[-1] if indices else None
    while i is not None:
        stable.add(i)
        i = previous[i]
    return stable


def _cells(text):
    body = text.removeprefix(TEXT_MARKER.decode()).rstrip("\n")
    return _CELL.split(body) if body else []


def _align(old, new):
    """Match equal cells first, keeping repeated cells in occurrence order."""
    available = defaultdict(list)
    for i in reversed(range(len(old))):
        available[old[i]].append(i)
    pairs = [(available[cell].pop(), j) for j, cell in enumerate(new) if available.get(cell)]
    del available
    stable = _in_order(i for i, _ in pairs)
    counts, counts_new = Counter(old), Counter(new)
    anchors, moves = [], []
    for k, (i, j) in enumerate(pairs):
        if k in stable:
            anchors.append((i, j))
        elif i != j and counts[old[i]] == counts_new[new[j]] == 1:
            moves.append((i + 1, j + 1, old[i].partition("]")[0] + "]"))
    # Pair unmatched cells only within the same run between stable anchors.
    matched_old = {i for i, _ in pairs}
    matched_new = {j for _, j in pairs}
    edits = []
    start = end = 0
    for left, right in [*anchors, (len(old), len(new))]:
        if start == left and end == right:
            start, end = left + 1, right + 1
            continue
        pending = defaultdict(deque)
        for i in range(start, left):
            if i not in matched_old:
                pending[old[i].partition("]")[0]].append(i)
        for j in range(end, right):
            if j not in matched_new and (queue := pending[new[j].partition("]")[0]]):
                edits.append((queue.popleft(), j))
        start, end = left + 1, right + 1
    paired = len(pairs) + len(edits)
    return len(new) - paired, len(old) - paired, edits, moves


def moved_cells(before, after):
    return iter(_align(_cells(before), _cells(after))[3])


_TOKEN = re.compile(r"(?:\d+\.\d*|\.\d+|\d+)(?:\*\^[+-]?\d+)?|\w+|\s+|[^\w\s]")


def _focus(before, after):
    """Show a bounded set of token edits in a long formula."""
    prefix, _, a = before.partition("\n")
    _, _, b = after.partition("\n")
    if prefix not in ("[Input]", "[Code]") or max(len(a), len(b)) > 32768:
        return None
    old, new = a.splitlines(), b.splitlines()
    if len(old) != len(new):
        return None
    changed = [(x, y) for x, y in zip(old, new, strict=True) if x != y]
    if not 1 <= len(changed) <= 3 or max(len(a), len(b)) < 48:
        return None
    differences = []
    for x, y in changed:
        left, right = _TOKEN.findall(x), _TOKEN.findall(y)
        # Bound the quadratic matcher on repetitive or generated expressions.
        if max(len(left), len(right)) > 256:
            start = 0
            while start < min(len(left), len(right)) and left[start] == right[start]:
                start += 1
            while min(len(left), len(right)) > start and left[-1] == right[-1]:
                left.pop()
                right.pop()
            spans = [("replace", start, len(left), start, len(right))]
        else:
            spans = SequenceMatcher(None, left, right, autojunk=False).get_opcodes()
        for kind, i, j, k, l in spans:
            if kind == "equal":
                continue
            parts = ["".join(left[i:j]), "".join(right[k:l])]
            if len(differences) == 3 or max(map(len, parts)) > 60:
                return None
            differences.append(" → ".join(json.dumps(v, ensure_ascii=False) for v in parts))
    return ", ".join(differences)


def _summary(old, new):
    added, removed, edits, moves = _align(old, new)
    counts = [
        (added, "added"),
        (removed, "removed"),
        (len(edits), "modified"),
        (len(moves), "possibly moved"),
    ]
    summary = ", ".join(f"{n} {label}" for n, label in counts if n)
    if summary:
        yield f"Cells: {summary}\n"
    for i, j, style in moves[:5]:
        yield f"Possible move {style} cell {i} -> {j}\n"
    for i, j in edits[:5]:
        if change := _focus(old[i], new[j]):
            yield f"Cell {j + 1}: {change}\n"


def section_blocks(blocks, name):
    """Match a heading and descendants until a sibling or higher heading."""
    level = None
    first = True
    for block in blocks:
        text = block.removeprefix("\n")
        label, _, title = text.partition("] ")
        if label.startswith("[") and label[1:] in HEADINGS:
            rank = HEADINGS.index(label[1:])
            if level is None or rank <= level:
                level = rank if title.strip().casefold() == name.strip().casefold() else None
        if level is not None:
            yield text if first else block
            first = False


def capture(path, blocks):
    """Spool real cell boundaries for one review without retaining notebook source."""
    directory = os.getenv("MMADIFF_REVIEW_DIR")
    if not directory:
        yield from blocks
        return
    oid = (
        subprocess.check_output(["git", "hash-object", "--no-filters", "--", str(path)])
        .decode()
        .strip()
    )
    with (Path(directory) / oid).open("w", encoding="utf-8") as cache:
        for block in blocks:
            cache.write(
                json.dumps(block.removeprefix("\n").removesuffix("\n"), ensure_ascii=False) + "\n"
            )
            yield block


def _view(oid, directory):
    if not oid.strip(b"0"):
        return []
    if directory:
        with (Path(directory) / oid.decode()).open(encoding="utf-8") as stream:
            return [json.loads(line) for line in stream]
    blob = subprocess.check_output(
        ["git", "cat-file", "blob", oid.decode()], stderr=subprocess.DEVNULL
    )
    return _cells(blob.decode("utf-8-sig"))


def write_review(command, stream, *, notebooks=False, stat=False, section=None):
    """Stream the full patch, annotating each file from Git's converted views."""
    wrote = False
    with tempfile.TemporaryDirectory() as tmp:
        env = os.environ.copy()
        directory = tmp if notebooks else None
        if directory:
            env["MMADIFF_REVIEW_DIR"] = directory
        if section:
            env["MMADIFF_REVIEW_SECTION"] = section
        with subprocess.Popen(command, stdout=subprocess.PIPE, env=env) as process:
            pair = None
            filename = b""
            for line in process.stdout:
                if line.startswith(b"diff --git "):
                    pair = None
                    filename = line.rstrip()
                if match := _INDEX.match(line):
                    a, b = pair = match.groups()
                    line = b"index " + a[:12] + b".." + b[:12] + line[match.end(2) :]
                elif pair and line.startswith((b"--- ", b"+++ ")):
                    path = line[4:].rstrip()
                    if path != b"/dev/null":
                        filename = path[2:] if path.startswith((b"a/", b"b/")) else path
                elif pair and line.startswith(b"@@ "):
                    # Textconv may still be running when the index header arrives.
                    try:
                        old, new = (_view(oid, directory) for oid in pair)
                    except (ValueError, OSError, subprocess.CalledProcessError):
                        notes = iter(())
                    else:
                        notes = _summary(old, new)
                    if stat:
                        counts = next(notes, "Cell counts unavailable\n").removeprefix("Cells: ")
                        stream.write(filename + b"  " + counts.encode())
                        wrote = True
                    else:
                        stream.writelines(hint.encode() for hint in notes)
                    pair = None
                if not stat:
                    stream.write(line)
                    wrote = True
            if process.wait():
                raise subprocess.CalledProcessError(process.returncode, command)
    return wrote


def compare(before, after, *, options, section=None, stat=False):
    """Review two saved notebooks without requiring a repository or Git."""

    def view(path):
        try:
            blocks = diff_blocks(read_notebook(path), **options)
            if section:
                blocks = section_blocks(blocks, section)
            return [b.removeprefix("\n").removesuffix("\n") for b in blocks]
        except ValueError as exc:
            raise ValueError(f"{path}: {exc}") from exc

    old, new = view(before), view(after)
    if old == new:
        yield "No notebook changes in the selected view.\n"
        return
    notes = _summary(old, new)
    if stat:
        yield next(notes, "Cell order changed.\n")
        return
    yield from notes

    def lines(cells):
        return ("\n\n".join(cells) + "\n").splitlines(keepends=True) if cells else []

    yield from unified_diff(lines(old), lines(new), str(before), str(after))
