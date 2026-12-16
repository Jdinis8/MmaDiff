# MmaDiff

Review Mathematica notebooks as plain-text Git diffs. Exports keep headings,
prose and inputs. No Mathematica installation is required.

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

## VS Code

1. Install Git and Python 3.10+ if needed.
2. [Download mmadiff-1.2.1.vsix](https://github.com/Jdinis8/MmaDiff/releases/download/v1.2.1/mmadiff-1.2.1.vsix).
3. In VS Code, press **F1**.
4. Run **Extensions: Install from VSIX...**
5. Select the downloaded file.
6. Reload VS Code if prompted.

Right-click a saved `.nb` in **Explorer** or **Source Control**.
Choose **MmaDiff: Review Unstaged Notebook** or **MmaDiff: Review Staged Notebook**.

[VS Code help](vscode/README.md)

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

## Example

Git shows the saved notebook structure.

```diff
-Cell[BoxData[RowBox[{"2", "+", "2"}]], "Input", CellLabel -> "In[1]:="]
+Cell[BoxData[RowBox[{"3", "+", "2"}]], "Input", CellLabel -> "In[8]:="]
```

MmaDiff shows the edit.

```diff
-2 + 2
+3 + 2
```

[Changelog](https://github.com/Jdinis8/MmaDiff/blob/main/CHANGELOG.md) ·
[Settings and examples](https://github.com/Jdinis8/MmaDiff/blob/main/docs/guide.md)
