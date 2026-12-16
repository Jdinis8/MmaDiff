# MmaDiff for VS Code

Download `mmadiff-1.2.0.vsix` from the [release](https://github.com/Jdinis8/MmaDiff/releases/tag/v1.2.0)
or extract it from the **vscode-extension** CI artifact. In VS Code run
**Extensions: Install from VSIX...** and select the file.

Open a trusted Git repository with Git and Python 3.10+ on PATH. The extension
includes the notebook renderer. No Mathematica or separate MmaDiff install
is needed. Python 3.10 users with a .mmadiff.toml file also need tomli.

1. Save the notebook in Mathematica.
2. In VS Code, open Source Control (Ctrl+Shift+G) and right-click a changed .nb file.
3. Choose **MmaDiff: Review Unstaged Notebook** to compare the index with the saved file.
4. Stage normally. Choose **MmaDiff: Review Staged Notebook** to compare HEAD with what is staged.

Both commands are also available from the Command Palette. Each opens a fresh
read-only snapshot. Run the command again after saving or staging.
No notebook code runs. Nothing is staged, saved or committed by the extension.

Saved results are hidden by default. Enable **MmaDiff: Show Outputs** and reopen
the comparison to include results. Metadata and formatting changes can still be
hidden. Use VS Code's ordinary Git diff to check the full notebook source.
Set **MmaDiff: Python Path** if VS Code cannot locate your Python interpreter.
