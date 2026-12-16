"""Read saved Git snapshots without changing the index or checking files out."""

import json
import subprocess
import sys
from pathlib import Path


def git(*args):
    return subprocess.check_output(["git", *args])


def changes(staged):
    args = ["diff", "--raw", "-z", "--no-abbrev", "--no-ext-diff", "--find-renames"]
    if staged:
        args.append("--cached")
    data = iter(git(*args, "--", "*.nb").split(b"\0"))
    for record in data:
        if not record:
            break
        old_mode, new_mode, old, new, status = record.decode().split()
        before = after = next(data).decode()
        if status.startswith(("R", "C")):
            after = next(data).decode()
        if status == "U" or old_mode[1:] == "120000" or new_mode == "120000":
            raise ValueError(f"Resolve conflicts or symlinks before reviewing {after}")
        yield after, (old, new, status == "D", before)
    if not staged:
        for path in git("ls-files", "--others", "--exclude-standard", "-z", "--", "*.nb").split(
            b"\0"
        ):
            if path:
                yield path.decode(), (None, None, False, path.decode())


def render(data, options):
    from mmadiff.notebook import parse_notebook
    from mmadiff.render import to_diff

    if data is None:
        return ""
    return to_diff(parse_notebook(data.decode("utf-8-sig")), **options)


def compare(paths, outputs):
    """Render only the two selected files, without Git or a workspace config."""
    left, right = map(Path, paths)
    for file in (left, right):
        if file.suffix != ".nb" or file.is_symlink() or not file.is_file():
            raise ValueError(f"Select two regular .nb files. Cannot read {file.name}")
    options = {"include_outputs": outputs}
    return {
        "before": left.name,
        "left": render(left.read_bytes(), options),
        "right": render(right.read_bytes(), options),
    }


def preview(staged, path, outputs):
    from mmadiff.preferences import preferences

    files = dict(changes(staged))
    if not path:
        return list(files)
    if path not in files:
        return None
    old, new, deleted, before = files[path]
    left = git("cat-file", "blob", old) if old and old.strip("0") else None
    if deleted:
        right = None
    elif staged:
        right = git("cat-file", "blob", new)
    else:
        file = Path(path)
        if (
            file.is_symlink()
            or not file.is_file()
            or not file.resolve().is_relative_to(Path.cwd().resolve())
        ):
            raise ValueError("Preview requires a regular notebook inside the repository.")
        right = file.read_bytes()
    options = preferences()
    options["include_outputs"] = outputs
    return {"before": before, "left": render(left, options), "right": render(right, options)}


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).with_name("renderer.whl")))
    try:
        mode, outputs, *files = sys.argv[1:]
        if mode == "compare":
            result = compare(files, outputs == "true")
        else:
            result = preview(mode == "staged", files[0], outputs == "true")
        print(json.dumps(result))
    except (OSError, ValueError, ImportError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
