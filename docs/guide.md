# MmaDiff guide

## Project preferences

All settings are optional. Create `.mmadiff.toml` in the working tree root to share
preferences across local review, conversion and the GitHub workflows.
Commit it to apply it on GitHub. These are the defaults.

```toml
# include_outputs = true  # Uncomment to include saved results in text exports.
include_messages = false
include_print = false
graphics = "fingerprint"
math_inputs = false
```

When `include_outputs` is unset, plain-text exports from `convert`, `sync`
and the generated branch omit saved results. Markdown and local Git diffs
keep them. To include diagnostics, set `include_print` and `include_messages` to `true`.
Setting `include_outputs = false` hides all three saved output styles.
Use `graphics = "source"` to see graphics definitions. The `math_inputs` option
only affects Markdown. Local commands use the current working tree's settings
even for historical comparisons. Explicit command-line switches override the
file. The export workflow also accepts repository variables, which take
precedence over the corresponding file settings.

## GitHub exports

The workflow writes plain text to `text/` by default. Change the existing
`MMADIFF_MARKDOWN` line under `env` in `.github/workflows/mmadiff.yml`
to `MMADIFF_MARKDOWN: "true"` to add `markdown/` copies. The branch keeps
earlier commits when you switch formats. The Actions preview compares only
`.txt` files. A single push with several commits produces a combined diff.

## Optional settings

On GitHub, open **Settings → Secrets and variables → Actions → Variables**.
After changing a variable, run **Actions → Sync notebook diffs → Run workflow**
to apply it without editing a notebook.

| Repository variable | Default | Effect |
|---|---|---|
| `MMADIFF_SYNC` | `true` | Set to `false` to pause publishing. |
| `MMADIFF_OUTPUT_DIR` | unset | Override the default folders with one relative directory for both formats, e.g. `docs/notes`. |
| `MMADIFF_EXCLUDE` | empty | Skip repository-relative paths or globs, one per line, e.g. `archive/*`. |
| `MMADIFF_OUTPUTS` | unset | Set to `true` to include results in text exports or `false` to omit results and diagnostics in both formats. |
| `MMADIFF_FINGERPRINTS` | `true` | Set to `false` for full graphics source instead of compact hashes. |
| `MMADIFF_REF` | `main` | MmaDiff version installed by other repositories. Use a reviewed commit ID to pin the converter. |

The default branch publishes to `MmaDiff`. To upgrade, replace the workflow
file and push it. The first run continues the history of the old `markdown`
branch if MmaDiff created it for the same source branch. The old branch stays
untouched. Other branches have independent
histories, e.g. `topic/orbits` publishes to `mmadiff/topic/orbits`. Reserve
these destinations for generated files. The workflow refuses to replace
unrelated history. It never writes to the source branch.

Each run compares notebook blob IDs against the last published source commit.
Unchanged files reuse their exports, including across renames. The converter
rebuilds when its code or settings change or the old source tree is unavailable.
The run summary shows how many conversions were reused. A malformed notebook
stops publication and leaves the previous snapshot in place.

## Local conversion with `mmadiff sync`

```sh
mmadiff sync
mmadiff sync --markdown
mmadiff sync --output-dir docs/notes --exclude 'archive/*' --no-outputs
```

Local sync updates only the requested formats. Use `--markdown` to keep both in sync.
Repeat `--exclude` for multiple patterns. Local sync reads working copies of tracked notebooks, includes saved
outputs and leaves staging and committing to you. Add new notebooks to Git
before running it. Edit the notebook as the source of truth. Generated files
carry a marker so sync can update them and remove obsolete tracked copies
after renames or deletions. It refuses to replace unmarked files.

## Review a pull request on GitHub

Open the pull request's **Checks** tab, select **Notebook review**, then open
the workflow run summary. The preview shows changes to `.nb` files since the
branches diverged. Download **notebook-review** from the run's artifacts for
the full text diff. The preview is limited to 128 KiB and the artifact is
kept for seven days.

For optional read-only PR reviews, copy [notebooks.yml](../.github/workflows/notebooks.yml)
to `.github/workflows/notebooks.yml`. It uses the same output, fingerprint and
exclusion variables. The external action follows `Jdinis8/MmaDiff@main`;
you can pin its `uses` line to a reviewed commit. Keep the full checkout
history so Git can find the merge base.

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

Run `mmadiff diff` to see the latest commit, or `mmadiff diff HEAD~1`
to see the preceding commit. This uses temporary Git settings and compares
merge commits to their first parent. Use `--no-outputs` to focus on inputs
and prose, or `--raw` to inspect fallback expressions.

To use Git's own commands, enable the driver once per clone.

```sh
mmadiff init
git diff -- '*.nb'
git diff --cached -- '*.nb'
```

Git compares the cell styles and displayed content. For example, changing
the first operand in the sample calculation produces this hunk.

```diff
 [Input]
-2 + 2
+3 + 2
```

For a review focused on inputs and prose, use
`git config --local diff.mmadiff.textconv "mmadiff textconv --no-outputs --"`.
This hides Output, Print and Message cells.

The display omits options (including initialization flags), group state and
some formatting. Unsupported cells show a short fingerprint, so editing their
contents remains visible and inserting a cell leaves later labels alone. If the notebook
cannot be parsed, the driver passes the original file through. Git still
stores the original notebook and may report changes even when the displayed
diff is empty. Use the raw view to audit all changes or create a patch.

```sh
git diff --no-textconv -- '*.nb'
```

To disable the local driver, run `git config --local --unset diff.mmadiff.textconv`.
If init added `*.nb diff=mmadiff` to `.git/info/attributes`, remove that line as well.
The local setting has no effect on GitHub's web diff.

## Convert a notebook

From the repository root, try the following commands after installation.

```sh
mmadiff convert tests/notebooks/basics.nb
mmadiff convert tests/notebooks/orbit.nb -o orbit.txt
mmadiff convert tests/notebooks/orbit.nb --markdown --math-inputs > orbit.md
mmadiff convert tests/notebooks/graphics.nb --markdown --no-outputs
```

Text is the default. Choose Markdown with `--markdown` or an explicit `-o FILE.md`.
Open `orbit.md` in a Markdown viewer with LaTeX support. The mean motion
equation should appear as

$$
n=\sqrt{\frac{G\,M}{{a}^{3}}}
$$

In Markdown, inputs appear in Wolfram code blocks and saved formulas appear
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
code. For supported xAct tensors, the converter checks upper and lower index
positions against the stored expression when the slots are available. It handles
common spinor indices, contractions, derivative displays and xPert labels.
Long rows break at operators or argument boundaries so edits to individual
terms are easier to find in Git.

### Review unsupported expressions

By default the generated branch and local commands summarize unsupported cells
with a short SHA-256 fingerprint. When possible, a plain expression accompanies
a formula that could not be typeset. A Markdown comment records a fingerprint
of the stored meaning for interpreted formulas, so a change behind an identical
display remains visible in the source diff.

Use `--raw` to include fallback source, graphics and the underlying Wolfram
expressions for interpreted formulas in Markdown. For example, use

```sh
mmadiff convert notebook.nb --raw -o review.md
mmadiff textconv --raw notebook.nb
mmadiff sync --raw
```

Use `inspect --json` for the original content of every cell. A changed fingerprint
signals a difference in source, which can include formatting. The first sync
after a converter update may change files even when their notebooks are unchanged.

### Check conversion coverage

```sh
mmadiff convert tests/notebooks/orbit.nb --report -o orbit.md 2> report.json
```

The JSON report goes to standard error. It counts all cells, omitted cells,
graphics and rendered cells (including fingerprints), and lists each cell
fallback by path, style and reason. Interactive controls are summarized by default.
The counts measure formatting coverage, not algebraic equivalence.

The formatter handles ordinary arithmetic precedence, explicit line breaks,
rectangular grids, common matrix wrappers, Mathematica messages and some
legacy box syntax. For example, the orbit input becomes `n = Sqrt[G M / a^3]`.
Formatting can change the internal grouping of held expressions. For example,
`(G M) / a^3` and `G M / a^3` evaluate identically but have distinct trees
inside `HoldComplete`. Use `inspect --json` to compare original box contents
or `git diff --no-textconv` to audit the full notebook, including options.

### Review graphics changes

Text exports keep plotting commands and skip saved graphics by default.
Set `include_outputs = true` to see the same short SHA-256 fingerprints
for saved graphics that local Git diffs show. A change to the underlying expression, including
formatting or compressed data, changes its fingerprint even if the image
looks identical. Use `--no-fingerprints` to show full graphics source. The default requires no
image rendering and adds no SVG files to the branch.

### Export 2D graphics locally

```sh
mmadiff convert tests/notebooks/graphics.nb --graphics -o graphics.md
```

Open `graphics.md` in a Markdown viewer. The saved circle is linked from
`graphics.figure-3.2.svg` beside it. Keep both files together. Expand
**Graphics source** to inspect the original expression when reviewing a diff.
The `--graphics` flag requires `-o FILE.md` so the converter knows where to save figures.

Supported drawings use numeric coordinates, circles, disks, points, lines,
rectangles, polygons, RGB colors and gray levels. The preview fits the drawing
to a white background with equal axis scales. Graphics with unsupported options,
axes, compressed data, labels or 3D content retain the full source instead.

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

See the [stress-test results](stress-results.md) to repeat the checks on local notebooks.
