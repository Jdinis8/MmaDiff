# MmaDiff

See what changed in a Mathematica notebook after a Git commit. MmaDiff
reads saved `.nb` files without running Mathematica or evaluating your code.

```diff
 [Input]
-n = Sqrt[G M / a^3]
+n = Sqrt[G M / a^4]
```

## Review on GitHub without a local install

1. Enable GitHub Actions and allow the workflow to create and write to the
   generated branch. No personal token or repository variable is required.
2. Copy [markdown.yml](https://github.com/Jdinis8/MmaDiff/blob/main/.github/workflows/markdown.yml)
   into your notebook repository at `.github/workflows/markdown.yml`.
   If you already installed MmaDiff, `mmadiff init --github` writes this file for you.
3. On your default branch, commit and push it.

```sh
git add .github/workflows/markdown.yml
git commit -m "Enable readable notebook diffs"
git push
```

The first run creates the **MmaDiff** branch with your existing notebooks.
After each notebook push, open **Actions → Sync notebook Markdown** for a
diff preview and a link to the full Markdown commit. To follow one notebook,
open its Markdown file and select **History**. For example, `research/orbit.nb`
becomes `markdown/research/orbit.md`. No pull or merge is needed.

Other branches publish to `mmadiff/<branch>`. One push can combine several
commits. If the rendered content stays the same, the workflow skips the commit.

## Review locally

Install once with Python 3.10+ and Git. With pipx, run

```sh
pipx install git+https://github.com/Jdinis8/MmaDiff.git
```

Or run `python -m pip install git+https://github.com/Jdinis8/MmaDiff.git`
inside a virtual environment. In your notebook repository, run

```sh
mmadiff diff
```

This shows the latest commit without changing your repository. Other useful commands include

| Command | What it does |
| --- | --- |
| `mmadiff diff HEAD~1` | Review the preceding commit. |
| `mmadiff diff --no-outputs` | Focus on code and prose in the latest commit. |
| `mmadiff init` | Enable `git diff` and `git show` in this clone. |
| `mmadiff convert notes.nb -o notes.md` | Write a readable Markdown copy. |
| `mmadiff sync` | Convert tracked notebooks locally. |

## What the diff shows

MmaDiff keeps cell content, formats common math, and skips notebook metadata.
A short fingerprint flags a change to a graphic or unsupported expression.
Use `--raw` for fallback source or `git show --no-textconv HEAD` for the original
commit, including options such as initialization flags. Review output is a
reading aid. It cannot establish mathematical equivalence.

[Guide and settings](https://github.com/Jdinis8/MmaDiff/blob/main/docs/guide.md) ·
[Stress tests](https://github.com/Jdinis8/MmaDiff/blob/main/docs/stress-results.md) ·
[MIT license](https://github.com/Jdinis8/MmaDiff/blob/main/LICENSE)
