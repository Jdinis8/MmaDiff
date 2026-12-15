"""Build a PR summary from Git's notebook textconv output."""

import os
import re
from pathlib import Path

from mmadiff.changes import SECTION_PATTERN, write_review
from mmadiff.preview import preview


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
        write_review(
            [
                "git",
                "-c",
                f"core.attributesFile={attributes}",
                "-c",
                f"diff.mmadiff.textconv={driver}",
                "-c",
                f"diff.mmadiff.xfuncname={SECTION_PATTERN}",
                "diff",
                "--abbrev=12",
                "--diff-algorithm=histogram",
                "--no-color",
                "--no-ext-diff",
                "--textconv",
                f"{base}...{head}",
                "--",
                "*.nb",
                *excluded,
            ],
            stream,
            flags=driver.split(),
        )
    with (
        report.open("rb") as data,
        Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as stream,
    ):
        stream.write(preview(data, artifact=True))


if __name__ == "__main__":
    main()
