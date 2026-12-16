# MmaDiff for VS Code

## Install or update

1. Install Git and Python 3.10+ if needed.
2. Open **Extensions** in VS Code.
3. Search for `@id:Jdinis8.mmadiff`.
4. Click **Install** or **Update**.

For manual installation, download the VSIX from [GitHub Releases](https://github.com/Jdinis8/MmaDiff/releases/latest)
and run **Extensions: Install from VSIX...**.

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
