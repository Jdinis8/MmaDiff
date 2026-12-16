# MmaDiff for VS Code

Compare saved Mathematica notebooks and review exactly which inputs you staged.
No Mathematica installation or separate MmaDiff CLI is required.

![A notebook diff with edits to Keplerian orbits](https://raw.githubusercontent.com/Jdinis8/MmaDiff/main/docs/preview.png)

## Compare two notebooks

1. Select two `.nb` files in Explorer.
2. Right-click and choose **MmaDiff: Compare Two Notebooks**.

Or press **F1** and run the same command to choose files outside a repository.
Requires Python 3.10+.

## Review changes

1. Open your Git folder in VS Code.
2. Save the notebook in Mathematica.
3. Right-click the `.nb` file in **Explorer** or **Source Control**.
4. Choose a command.

| MmaDiff command | What you see |
|---|---|
| Review Unstaged Notebook | Saved edits since staging |
| Review Staged Notebook | What your next commit includes |

Previews are read-only and refresh when you save or stage. A staged preview
shows only what Git has staged. Saved outputs are hidden by default.

## Manual installation

1. Download the VSIX from [GitHub Releases](https://github.com/Jdinis8/MmaDiff/releases/latest).
2. Press **F1** and run **Extensions: Install from VSIX...**
3. Select the file.

## Quick fixes

- Missing menu? Press **F1** and type **MmaDiff**. Check Workspace Trust.
- Missing Python? Set **MmaDiff: Python Path** in Settings.
- Using Python 3.10 with `.mmadiff.toml`? Install `tomli` in that interpreter.
- Want saved results? Enable **MmaDiff: Show Outputs** and reopen the preview.
- Need metadata or formatting? Open the original Git diff.
