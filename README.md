# MmaDiff

Review Mathematica notebooks as plain-text Git diffs. Exports keep headings,
prose and inputs. No Mathematica installation is required.

## VS Code

1. Open **Extensions**.
2. Search for [`@id:Jdinis8.mmadiff`](https://marketplace.visualstudio.com/items?itemName=Jdinis8.mmadiff).
3. Click **Install**.

Right-click a notebook in Source Control to review edits before committing.
Select two `.nb` files in Explorer to compare saved versions. Previews refresh on save.

![VS Code comparing two saved Mathematica notebooks](https://raw.githubusercontent.com/Jdinis8/MmaDiff/main/docs/preview.png)

Requires Python 3.10+. Git is needed for repository reviews. [Manual install and help](vscode/README.md)

## GitHub setup

Save this as `.github/workflows/mmadiff.yml` and push it to `main`.
Enable GitHub Actions and allow writes to the generated `MmaDiff` branch.
No local installation is required.

```yaml
name: Notebook diffs
on:
  push:
    branches: [main]
permissions:
  contents: write
jobs:
  sync:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: Jdinis8/MmaDiff@v1
        with:
          mode: sync
```

Push `.nb` files as usual. Browse `text/` on the **MmaDiff** branch or open
the workflow summary to see changes. Saved outputs are omitted by default.

For read-only pull request summaries, use [`mode: review`](https://github.com/Jdinis8/MmaDiff/blob/main/docs/guide.md#review-a-pull-request-on-github).
Already using the [copyable workflow](https://github.com/Jdinis8/MmaDiff/blob/main/.github/workflows/mmadiff.yml)? Keep it. Only one sync workflow is needed.

## Local use (optional)

With Python 3.10+, Git and pipx installed, run

```sh
pipx install git+https://github.com/Jdinis8/MmaDiff.git
mmadiff compare old.nb new.nb       # Compare two files without a repository
mmadiff diff                       # Review the latest commit
mmadiff diff --staged              # Review changes before committing
mmadiff init                       # Enable git diff and git show in this clone
mmadiff convert notes.nb -o notes.txt
mmadiff sync                       # Export tracked notebooks to text/
```

[Changelog](https://github.com/Jdinis8/MmaDiff/blob/main/CHANGELOG.md) ·
[Settings and examples](https://github.com/Jdinis8/MmaDiff/blob/main/docs/guide.md)
