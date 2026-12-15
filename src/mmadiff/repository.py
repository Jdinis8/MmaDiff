"""Local Git integration. Only init writes configuration or files."""

import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from importlib.resources import files
from pathlib import Path

_RULE = "*.nb diff=mmadiff"


def _git(*args):
    return os.fsdecode(subprocess.check_output(["git", *args])).rstrip("\r\n")


def _driver(flags=()):
    executable = shutil.which("mmadiff")
    if not executable:
        raise ValueError("Install the mmadiff command on PATH first")
    path = Path(executable).absolute().as_posix()
    return shlex.join([path, "textconv", *flags, "--"])


def initialize(github=False):
    root = Path(_git("rev-parse", "--show-toplevel"))
    if github:
        folder = root / ".github" / "workflows"
        target = folder / "mmadiff.yml"
        if any(p.is_symlink() for p in (folder.parent, folder, target)):
            raise ValueError("Refusing to install a workflow through a symbolic link")
        for other in (*folder.glob("*.yml"), *folder.glob("*.yaml")):
            if other == target or other.is_symlink() or not other.is_file():
                continue
            source = other.read_bytes()
            if b"MMADIFF_SYNC" in source and b"MmaDiff-Source:" in source:
                raise ValueError(
                    f"Found another MmaDiff publisher at {other}. "
                    "Save its settings and remove it before installing this workflow."
                )
        template = files("mmadiff").joinpath(target.name).read_text(encoding="utf-8")
        folder.mkdir(parents=True, exist_ok=True)
        if target.exists():
            if target.read_text(encoding="utf-8") != template:
                raise ValueError(f"Existing workflow left unchanged at {target}")
        else:
            with target.open("x", encoding="utf-8") as stream:
                stream.write(template)
        return "Workflow ready. Commit and push .github/workflows/mmadiff.yml to enable it."

    driver = _driver()
    current = subprocess.run(
        ["git", "config", "--local", "--get", "diff.mmadiff.textconv"],
        check=False,
        capture_output=True,
        text=True,
    )
    if current.returncode not in (0, 1):
        raise ValueError(current.stderr.strip())
    if current.returncode == 0 and current.stdout.strip() not in (driver, "mmadiff textconv --"):
        raise ValueError("Existing diff.mmadiff.textconv left unchanged. Check git config --local.")
    attr = _git("check-attr", "diff", "--", "mmadiff-probe.nb").rsplit(": ", 1)[-1]
    if attr not in ("mmadiff", "unspecified"):
        raise ValueError(f"Existing notebook diff attribute left unchanged ({attr})")
    path = Path(_git("rev-parse", "--git-path", "info/attributes"))
    if attr == "unspecified":
        if path.is_symlink() or path.parent.is_symlink():
            raise ValueError("Refusing to edit symbolic link to Git attributes")
        path.parent.mkdir(parents=True, exist_ok=True)
        content = path.read_bytes() if path.exists() else b""
        with path.open("ab") as stream:
            if content and not content.endswith(b"\n"):
                stream.write(b"\n")
            stream.write((_RULE + "\n").encode())
    _git("config", "--local", "diff.mmadiff.textconv", driver)
    return "Notebook review enabled in this clone. Try git diff or git show HEAD."


def show(commit, flags):
    """Use a temporary attributes file so a first review needs no init."""
    try:
        rev = _git("rev-parse", "--verify", "--quiet", "--end-of-options", commit + "^{commit}")
    except subprocess.CalledProcessError as exc:
        raise ValueError(
            f"Cannot resolve {commit!r}. Run inside a Git repository with a commit."
        ) from exc
    with tempfile.TemporaryDirectory() as tmp:
        attrs = Path(tmp) / "attributes"
        attrs.write_text(_RULE + "\n", encoding="utf-8")
        cmd = [
            "git",
            "-c",
            f"core.attributesFile={attrs.as_posix()}",
            "-c",
            f"diff.mmadiff.textconv={_driver(flags)}",
            "show",
            "--format=",
            "--root",
            "--diff-merges=first-parent",
            "--no-ext-diff",
            "--textconv",
            "--no-color",
            rev,
            "--",
            ":(top,glob)**/*.nb",
        ]
        # Stream potentially large patches without buffering them in Python.
        with subprocess.Popen(cmd, stdout=subprocess.PIPE) as process:
            first = process.stdout.read(1)
            if first:
                sys.stdout.buffer.write(first)
                shutil.copyfileobj(process.stdout, sys.stdout.buffer)
            if process.wait():
                raise ValueError(f"Could not review {commit}")
        if not first:
            print("No notebook changes in the selected view.")
