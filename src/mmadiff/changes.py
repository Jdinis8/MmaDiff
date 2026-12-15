"""Notebook-aware Git hunk labels and conservative move hints."""

import re
import subprocess
from bisect import bisect_left
from collections import Counter

from .notebook import NotebookError, parse_notebook
from .preferences import preferences
from .render import HEADINGS, to_diff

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


def moved_cells(before, after):
    """Only consider unique whole cells that changed relative order."""
    old, new = (_CELL.split(text.rstrip("\n")) for text in (before, after))
    counts, counts_new = Counter(old), Counter(new)
    positions = {cell: i for i, cell in enumerate(old, 1) if counts[cell] == counts_new[cell] == 1}
    common = [(positions[cell], i, cell) for i, cell in enumerate(new, 1) if cell in positions]
    stable = _in_order(old_pos for old_pos, _, _ in common)
    for index, (start, end, cell) in enumerate(common):
        if index in stable or start == end:
            continue
        if cell.startswith(("[Input]\n", "[Code]\n", "[Text]\n")):
            yield start, end, cell.split("\n", 1)[0]


def _view(oid, flags):
    blob = subprocess.check_output(
        ["git", "cat-file", "blob", oid.decode("ascii")], stderr=subprocess.DEVNULL
    )
    text = blob.decode("utf-8-sig")
    if flags is None:
        return text
    options = preferences()
    if "--no-outputs" in flags:
        options["include_outputs"] = False
    if "--no-fingerprints" in flags:
        options["fingerprints"] = False
    return to_diff(parse_notebook(text), raw="--raw" in flags, **options)


def _hints(pair, flags):
    try:
        before, after = (_view(oid, flags) for oid in pair)
    except (NotebookError, UnicodeError, OSError, subprocess.CalledProcessError):
        return
    for old, new, style in moved_cells(before, after):
        yield f"Possible move {style} cell {old} -> {new}\n".encode()


def write_review(command, stream, *, flags=None):
    """Stream Git's patch. Revisit blobs only for files with matching changed lines."""
    pair = None
    removed = set()
    added = set()
    wrote = False
    with subprocess.Popen(command, stdout=subprocess.PIPE) as process:
        for line in process.stdout:
            if line.startswith(b"diff --git "):
                if pair and not removed.isdisjoint(added):
                    stream.writelines(_hints(pair, flags))
                pair = None
                removed.clear()
                added.clear()
            elif match := _INDEX.match(line):
                pair = match.groups()
                if any(not oid.strip(b"0") for oid in pair):
                    pair = None
            elif pair and line[:1] in (b"+", b"-"):
                content = line[1:].strip()
                if content and not content.startswith(b"["):
                    (added if line.startswith(b"+") else removed).add(hash(content))
            stream.write(line)
            wrote = True
        if process.wait():
            raise subprocess.CalledProcessError(process.returncode, command)
    if pair and not removed.isdisjoint(added):
        stream.writelines(_hints(pair, flags))
    return wrote
