"""Build a PR summary from Git's notebook textconv output."""

import os
import re
import subprocess
from pathlib import Path

PREVIEW_BYTES = 128 * 1024


def summary(report: Path) -> str:
    title = "## Mathematica notebook changes\n\n"
    with report.open("rb") as stream:
        data = stream.read(PREVIEW_BYTES + 1)
    if not data:
        return title + "No changes in the selected cell content. Check the raw diff for options.\n"

    preview = data[:PREVIEW_BYTES].decode("utf-8", errors="replace")
    # Notebook strings must not be able to close the Markdown fence.
    longest = max((len(run) for run in re.findall(r"`+", preview)), default=0)
    fence = "`" * max(3, longest + 1)
    if len(data) > PREVIEW_BYTES:
        title += "Preview truncated. Download **notebook-review** for the complete diff.\n\n"
    preview = preview.rstrip("\n")
    return f"{title}{fence}diff\n{preview}\n{fence}\n"


def main() -> None:
    base, head = os.environ["BASE_SHA"], os.environ["HEAD_SHA"]
    if not all(re.fullmatch("[0-9a-f]{40}", sha) for sha in (base, head)):
        raise SystemExit("Notebook review requires a pull_request event with both commit IDs.")
    outputs = os.environ.get("INCLUDE_OUTPUTS", "true").lower()
    if outputs not in {"true", "false"}:
        raise SystemExit("include-outputs must be true or false")
    driver = "mmadiff textconv"
    if outputs == "false":
        driver += " --no-outputs"
    if os.getenv("FINGERPRINTS", "true").lower() == "false":
        driver += " --no-fingerprints"
    driver += " --"
    excluded = [
        ":(exclude)" + pattern.strip()
        for pattern in os.getenv("EXCLUDE", "").splitlines()
        if pattern.strip()
    ]
    attributes = Path(__file__).resolve().parents[1] / ".gitattributes"
    report = Path(os.environ["RUNNER_TEMP"]) / "notebooks.diff"
    with report.open("wb") as stream:
        subprocess.run(
            [
                "git",
                "-c",
                f"core.attributesFile={attributes}",
                "-c",
                f"diff.mmadiff.textconv={driver}",
                "diff",
                "--no-color",
                "--no-ext-diff",
                "--textconv",
                f"{base}...{head}",
                "--",
                "*.nb",
                *excluded,
            ],
            stdout=stream,
            check=True,
        )
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as stream:
        stream.write(summary(report))


if __name__ == "__main__":
    main()
