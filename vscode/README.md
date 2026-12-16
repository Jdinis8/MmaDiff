# MmaDiff for VS Code

## Install or update

1. Install Git and Python 3.10+ if needed.
2. [Download mmadiff-1.2.1.vsix](https://github.com/Jdinis8/MmaDiff/releases/download/v1.2.1/mmadiff-1.2.1.vsix).
3. In VS Code, press **F1**.
4. Run **Extensions: Install from VSIX...**
5. Select the downloaded file.
6. Reload VS Code if prompted.

## Review changes

1. Open your Git folder in VS Code.
2. Save the notebook in Mathematica.
3. Right-click the `.nb` file in **Explorer** or **Source Control**.
4. Choose a command.

| MmaDiff command | What you see |
|---|---|
| Review Unstaged Notebook | Saved edits since staging |
| Review Staged Notebook | What your next commit includes |

Run the command again after saving or staging. Previews are read-only.

## Quick fixes

- Missing menu? Press **F1** and type **MmaDiff**. Check Workspace Trust.
- Missing Python? Set **MmaDiff: Python Path** in Settings.
- Using Python 3.10 with `.mmadiff.toml`? Install `tomli` in that interpreter.
- Want saved results? Enable **MmaDiff: Show Outputs** and reopen the preview.
- Need metadata or formatting? Open the original Git diff.
