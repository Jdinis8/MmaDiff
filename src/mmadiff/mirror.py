"""Build a text-first Git tree from committed notebook blobs, one at a time."""

import hashlib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from .changes import SECTION_PATTERN, write_review
from .notebook import parse_notebook
from .preferences import preferences
from .preview import preview
from .sync import excluded, output_dir, render_file


def _git(*args, data=None, env=None):
    return subprocess.check_output(["git", *args], input=data, env=env)


def _files(commit, suffix):
    files = {}
    for entry in _git("ls-tree", "-rz", commit).split(b"\0"):
        if not entry:
            continue
        meta, name = entry.split(b"\t", 1)
        mode, _, oid = meta.split()
        if name.endswith(suffix) and mode in (b"100644", b"100755"):
            files[os.fsdecode(name)] = oid.decode("ascii")
    return files


def _key(settings):
    """A converter change must invalidate even unchanged notebook blobs."""
    digest = hashlib.sha256(repr(settings).encode())
    for module in sorted(Path(__file__).parent.glob("*.py")):
        digest.update(module.read_bytes())
    return digest.hexdigest()


def _cached(previous, key, root):
    if not previous:
        return {}
    title = _git("log", "-1", "--format=%s", previous).decode().strip()
    match = re.fullmatch(r"Sync notebooks for ([0-9a-f]{40}) / ([0-9a-f]{64})", title)
    if not match or match[2] != key:
        return {}
    source = match[1]
    # Shallow runners may lack the last published source tree. No blob data
    # is needed for this lookup. Rebuild if the source history was rewritten.
    if subprocess.run(
        ["git", "cat-file", "-e", source + "^{tree}"], check=False, capture_output=True
    ).returncode:
        fetch = subprocess.run(
            ["git", "fetch", "--depth=1", "--no-tags", "--filter=blob:none", "origin", source],
            check=False,
        )
        if fetch.returncode:
            return {}
    outputs = _files(previous, b".txt")
    result = {}
    for name, oid in _files(source, b".nb").items():
        path = _destination(name, root)
        if path in outputs:
            result[oid] = outputs[path]
    return result


def _destination(name, root):
    return (root / Path(name).with_suffix(".txt")).as_posix()


def _convert(name, oid, options):
    raw = _git("cat-file", "blob", oid)
    try:
        cells = parse_notebook(raw.decode("utf-8-sig"))
        del raw
        report = {}
        data = render_file(cells, report=report, **options).encode("utf-8")
        blob = _git("hash-object", "-w", "--stdin", data=data).decode().strip()
    except ValueError as exc:
        raise ValueError(f"{name}: {exc}") from exc
    return blob, len(report["fallbacks"])


def build_tree(previous, root, exclude, options):
    key = _key((root, exclude, options))
    cache = _cached(previous, key, root)
    index = bytearray()
    converted = reused = fallbacks = 0
    for name, oid in _files("HEAD", b".nb").items():
        if excluded(name, exclude):
            continue
        if oid in cache:
            reused += 1
        else:
            cache[oid], count = _convert(name, oid, options)
            fallbacks += count
            converted += 1
        dest = _destination(name, root)
        index.extend(f"100644 {cache[oid]}\t".encode() + os.fsencode(dest) + b"\0")

    # Batch all paths into a disposable index. Never check out the mirror or
    # stage the user's changes. Removed and excluded notebooks drop out here.
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        _git("read-tree", "--empty", env=env)
        _git("update-index", "-z", "--index-info", data=bytes(index), env=env)
        tree = _git("write-tree", env=env).decode().strip()
    return tree, key, converted, reused, fallbacks


def _flag(name):
    value = os.environ[name].lower()
    if value not in ("true", "false"):
        raise ValueError(f"{name} must be true or false")
    return value == "true"


def main():
    root = output_dir(os.environ.get("MMADIFF_OUTPUT_DIR") or "text")
    patterns = [p.strip() for p in os.getenv("MMADIFF_EXCLUDE", "").splitlines() if p.strip()]
    options = preferences()
    for key, variable in (
        ("include_outputs", "MMADIFF_OUTPUTS"),
        ("fingerprints", "MMADIFF_FINGERPRINTS"),
    ):
        if os.environ.get(variable):
            options[key] = _flag(variable)
    result = build_tree(sys.argv[1], root, patterns, options)
    tree, key, converted, reused, fallbacks = result
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as summary:
        print(
            f"Converted {converted} · Reused {reused} · Fallback cells in new conversions {fallbacks}\n",
            file=summary,
        )
        previous = sys.argv[1]
        if previous and _git("rev-parse", previous + "^{tree}").decode().strip() != tree:
            with tempfile.TemporaryFile() as patch, tempfile.TemporaryDirectory() as tmp:
                attrs = Path(tmp) / "attributes"
                attrs.write_text("*.txt diff=mmadifftext\n", encoding="utf-8")
                write_review(
                    [
                        "git",
                        "-c",
                        f"core.attributesFile={attrs.as_posix()}",
                        "-c",
                        f"diff.mmadifftext.xfuncname={SECTION_PATTERN}",
                        "diff",
                        "--full-index",
                        "--diff-algorithm=histogram",
                        "--no-color",
                        "--no-ext-diff",
                        "--no-textconv",
                        "--unified=2",
                        previous,
                        tree,
                        "--",
                        "*.txt",
                    ],
                    patch,
                )
                if patch.tell():
                    patch.seek(0)
                    summary.write(preview(patch))
                else:
                    summary.write("No plain-text changes.\n")
    print(tree, key)


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        raise SystemExit(str(error)) from error
