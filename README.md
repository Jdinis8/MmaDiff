# MmaDiff

MmaDiff turns Mathematica notebooks into Markdown you can review on GitHub.
Push `research/orbit.nb` to your default branch and GitHub Actions updates
`markdown/research/orbit.md` on a separate **`markdown` branch**.
Your source branch stays untouched. No extra pull or merge is needed.

## Enable automatic Markdown in your repository

You only need **one workflow file**. No local installation or Mathematica license is required.

1. Copy [markdown.yml](.github/workflows/markdown.yml) to
   `.github/workflows/markdown.yml` in your notebook repository.
2. In that copy, replace `run: python -m pip install .` with this line, keeping the indentation.

   ```yaml
   run: python -m pip install "git+https://github.com/Jdinis8/MmaDiff.git@22139d9b12a16a292e7560639bd899be4e0e0660"
   ```

3. Commit the workflow and push it to your default branch.

   ```sh
   git add .github/workflows/markdown.yml
   git commit -m "Enable Markdown sync for Mathematica notebooks"
   git push
   ```

4. On GitHub, open **Settings → Secrets and variables → Actions → Variables**.
   Click **New repository variable**, name it `MMADIFF_SYNC` and set it to `true`.
5. Open **Actions → Sync notebook Markdown → Run workflow** and select
   your default branch. This creates the `markdown` branch and saves the
   first snapshot. If you skip this step, the first push changing a notebook
   establishes the baseline.

## View a notebook diff

Push your next notebook edit as usual. Open **View Markdown changes** in the
workflow run summary, or switch to `markdown` on GitHub and open its latest
commit. For one file, open the generated `.md` file and select **History**.

The first snapshot contains only generated Markdown. Later runs update the
same paths, including renames and deletions. A push with several commits
produces one combined diff. Unchanged Markdown produces no new commit.
Each generated commit names the source commit it represents.

## Branches and permissions

- The default branch publishes to `markdown`. Other branches have independent
  histories. For example, `topic/orbits` publishes to `mmadiff/topic/orbits`.
- Reserve `markdown` and `mmadiff/*` for the workflow. It needs permission to
  create and push to these branches. It refuses to replace unrelated history
  and never force-pushes. Set `MMADIFF_SYNC` to `false` to disable publishing.
- **Upgrading from same-branch sync?** Replace your workflow with the new
  copy, keeping the MmaDiff installation line from step 2. Run it once to
  initialize the mirror. Existing Markdown on your source branch stays in
  place until you choose to remove it.

## Local conversion with `mmadiff sync`

The local command reads working copies of tracked notebooks, includes saved
outputs and leaves staging and committing to you. Add new notebooks to Git
before running it. Edit the notebook as the source of truth. Generated files
carry a marker so sync can update them and remove obsolete tracked copies
after renames or deletions. It refuses to replace unmarked Markdown files.

## Review a pull request on GitHub

Open the pull request's **Checks** tab, select **Notebook review**, then open
the workflow run summary. The preview shows changes to `.nb` files since the
branches diverged. Download **notebook-review** from the run's artifacts for
the full text diff. The preview is limited to 128 KiB and the artifact is
kept for seven days.

This repository includes the workflow. To use it in another repository after
MmaDiff is published, copy [notebooks.yml](.github/workflows/notebooks.yml)
to `.github/workflows/notebooks.yml` and replace its last step with the
following, substituting a reviewed MmaDiff commit SHA for the placeholder.

```yaml
      - uses: Jdinis8/MmaDiff@COMMIT_SHA
        with:
          include-outputs: "false"
```

Omit `with` to include saved outputs, messages and print cells. Keep the full
checkout history so Git can find the merge base. The action runs on Linux
with Python 3.10 or newer and requires only read access to the repository.
Use the `pull_request` event. No local setup is required for reviewers.

The summary uses the same display rules as the Git driver below. Check
**Files changed** for the original notebook diff, including options the
display omits. Reports can contain notebook text and saved results, so
reviewers should treat them as having the same sensitivity as the source.

## Local development

Use Python 3.10 or later. From the repository root on Linux or macOS, run

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
mmadiff --help
python -m mmadiff --version
python -m unittest discover -s tests -v
```

On Windows PowerShell, activate the environment with `.venv\Scripts\Activate.ps1`.
Reinstall after editing the source, or use `python -m pip install -e .` for development.

## Review notebook changes in Git

Preview a notebook as Git will see it, even before you stage a file.

```sh
mmadiff textconv -- tests/notebooks/basics.nb
```

This repository includes `*.nb diff=mmadiff` in `.gitattributes`. Add the same
line to the root `.gitattributes` in any other repository where you want this
view. Each collaborator enables the driver once per clone. Keep `mmadiff`
on Git's PATH, for example by activating your virtual environment.

```sh
git config --local diff.mmadiff.textconv "mmadiff textconv --"
git diff -- '*.nb'
git diff --cached -- '*.nb'
```

Git compares the cell styles and displayed content. For example, changing
the first operand in the sample calculation produces this hunk.

```diff
 [Input]
-2+2
+3+2
```

For a review focused on inputs and prose, use
`git config --local diff.mmadiff.textconv "mmadiff textconv --no-outputs --"`.
This hides Output, Print and Message cells.

The display omits options (including initialization flags), group state and
some formatting. Unsupported boxes retain their source. If the notebook
cannot be parsed, the driver passes the original file through. Git still
stores the original notebook and may report changes even when the displayed
diff is empty. Use the raw view to audit all changes or create a patch.

```sh
git diff --no-textconv -- '*.nb'
```

To disable the local driver, run `git config --local --unset diff.mmadiff.textconv`.
The local setting has no effect on GitHub's web diff.

## Convert a notebook

From the repository root, try the following commands after installation.

```sh
mmadiff convert tests/notebooks/basics.nb
mmadiff convert tests/notebooks/orbit.nb --math-inputs > orbit.md
mmadiff convert tests/notebooks/graphics.nb --no-outputs
```

Open `orbit.md` in a Markdown viewer with LaTeX support. The mean motion
equation should appear as

$$
n=\sqrt{\frac{G\,M}{{a}^{3}}}
$$

By default, inputs appear in Wolfram code blocks and saved formulas appear
as display math. Use `--math-inputs` for mathematical input cells and
`--no-outputs` to omit Output, Message and Print cells. The equivalent Python is

```python
from mmadiff.notebook import read_notebook
from mmadiff.render import to_markdown

cells = read_notebook("tests/notebooks/orbit.nb")
print(to_markdown(cells, math_inputs=True))
```

The converter handles headings, text, inline math, rows, fractions, square
roots, superscripts, subscripts and overscripts. It reconstructs the displayed
notation for review. It does not evaluate expressions or guarantee executable
code. If a box is unsupported, the entire cell content appears in a labeled
raw source block with its path and the reason. This includes graphics and
many xAct expressions. Use `inspect --json` for the original content of all cells.

## Inspect a notebook

Try these examples from the repository root after installing the package.

```sh
mmadiff inspect tests/notebooks/basics.nb
mmadiff inspect tests/notebooks/orbit.nb
python -m mmadiff inspect tests/notebooks/graphics.nb --json
```

The first example lists four cells. The path `3.2` identifies the saved output,
the second cell inside the third item. Paths start at 1 and include closed groups.
The orbit example has nested sections and an inline formula. Inline cells stay
inside their parent content. Notebook options and cached outlines are skipped.

The default view shortens long expressions. Use `--json` for the full content
expression of each cell, including any saved graphics boxes. You can also
inspect the same values in Python.

```python
from mmadiff.notebook import read_notebook

for cell in read_notebook("tests/notebooks/orbit.nb"):
    if cell.style == "Input":
        print(cell.path, cell.content)
```

The reader recognizes `Notebook[{...}]`, `Cell[...]` and grouped cells. It checks
structural delimiters and treats cell expressions as source text. It does
not validate Wolfram Language semantics or run any code from the notebook.

## License

MIT. See [LICENSE](LICENSE).
