# MmaDiff

Push a Mathematica notebook and review a plain-text diff on GitHub. No local
installation or Mathematica license is needed. Text files keep headings, prose
and inputs. Saved outputs are omitted and Markdown is off by default.

```diff
 [Input]
-n = Sqrt[G M / a^3]
+n = Sqrt[G M / a^4]
```

## Set up GitHub once

Enable GitHub Actions and allow the workflow to create and update the
**MmaDiff** branch. From the root of your notebook repository on its default
branch, run these commands to download [the workflow](https://github.com/Jdinis8/MmaDiff/blob/main/.github/workflows/mmadiff.yml)
and push it. The download replaces any existing copy of this workflow.

**Upgrading?** If `.github/workflows/markdown.yml` is your old MmaDiff workflow,
save any custom settings and run `git rm .github/workflows/markdown.yml` first.
Commit the removal and the new file together so only one workflow runs.

```sh
mkdir -p .github/workflows
curl -fsSL https://raw.githubusercontent.com/Jdinis8/MmaDiff/main/.github/workflows/mmadiff.yml -o .github/workflows/mmadiff.yml
git add .github/workflows/mmadiff.yml
git commit -m "Enable plain-text notebook diffs"
git push
```

The first run copies each notebook’s readable content to the **MmaDiff**
branch. For example, `research/orbit.nb` becomes `text/research/orbit.txt`.
Push your next notebook edit as usual. Open **Actions → Sync notebook diffs**
for the text diff, or open the `.txt` file on **MmaDiff** and click **History**.
You never need to merge or pull the generated branch.

## Optional Markdown

To generate Markdown **alongside the text files**, change one line near the
top of `.github/workflows/mmadiff.yml` from `"false"` to `"true"`.

```yaml
env:
  MMADIFF_MARKDOWN: "true"
```

Commit and push the edited workflow. You’ll also get
`markdown/research/orbit.md`. The Actions preview still shows only text.

Earlier commits stay available. The first text-only snapshot removes the old
`.md` copies from the branch tip unless you enable the flag before pushing.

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
| `mmadiff init --github` | Install the workflow in a new repository instead of downloading it. |
| `mmadiff convert notes.nb -o notes.txt` | Export one notebook as text. |
| `mmadiff convert notes.nb --markdown` | Print Markdown instead of text. |
| `mmadiff sync` | Export tracked notebooks to `text/`. |
| `mmadiff sync --markdown` | Also write Markdown copies to `markdown/`. |

## What the diff shows

Reevaluating a notebook and changing only saved results leaves the default
`.txt` files unchanged. This includes saved plots. The plotting code stays visible.
To include results in GitHub text exports, set the Actions repository variable
`MMADIFF_OUTPUTS` to `true`. Local Git diffs and optional Markdown retain results
by default. MmaDiff skips metadata, print logs and messages by default and
never evaluates notebook code.
A short fingerprint flags a change to a graphic or unsupported expression.
Use `--raw` for fallback source or `git show --no-textconv HEAD` for the original
commit, including options such as initialization flags. Review output is a
reading aid. It cannot establish mathematical equivalence.

[Guide and settings](https://github.com/Jdinis8/MmaDiff/blob/main/docs/guide.md) ·
[Stress tests](https://github.com/Jdinis8/MmaDiff/blob/main/docs/stress-results.md) ·
[MIT license](https://github.com/Jdinis8/MmaDiff/blob/main/LICENSE)
