"""Bounded Markdown previews shared by GitHub workflows."""

import re

PREVIEW_BYTES = 128 * 1024


def preview(stream, *, artifact=False) -> str:
    title = "## Mathematica notebook changes\n\n"
    data = stream.read(PREVIEW_BYTES + 1)
    if not data:
        return title + "No changes in the selected cell content. Check the raw diff for options.\n"

    preview = data[:PREVIEW_BYTES].decode("utf-8", errors="replace")
    # Notebook strings must not be able to close the Markdown fence.
    longest = max((len(run) for run in re.findall(r"`+", preview)), default=0)
    fence = "`" * max(3, longest + 1)
    if len(data) > PREVIEW_BYTES:
        more = "Download **notebook-review**" if artifact else "Open the Markdown commit"
        title += f"Preview truncated. {more} for the complete diff.\n\n"
    preview = preview.rstrip("\n")
    return f"{title}{fence}diff\n{preview}\n{fence}\n"
