# MmaDiff guide

## Compatibility

Within 1.x, existing command names, flags, default output selection, the
`MmaDiff` branch and the `text/` directory remain supported. Text exports
use UTF-8 and LF endings. Local reviews include saved outputs by default.
Notebook code is never evaluated.

We check complete example exports and Git views in CI. A correction that
changes existing output must include a regression test and a changelog entry.
Breaking changes to commands or the default layout require a new major version.
To keep historical output reproducible, pin `MMADIFF_REF` to a commit and
install that same commit locally. Review summaries are estimates for people.
Use `inspect --json` to inspect cell contents programmatically.

## Project preferences

All settings are optional. Create `.mmadiff.toml` in the working tree root to share
preferences across local review, conversion and the GitHub workflows.
Commit it to apply it on GitHub. These are the defaults.

```toml
# include_outputs = true  # Uncomment to include saved results in text exports.
include_messages = false
include_print = false
graphics = "fingerprint"
```

When `include_outputs` is unset, plain-text exports from `convert`, `sync`
and the generated branch omit saved results. Local Git diffs
keep them. To include diagnostics, set `include_print` and `include_messages` to `true`.
Setting `include_outputs = false` hides all three saved output styles.
Use `graphics = "source"` to see graphics definitions.
Local commands use the current working tree's settings
even for historical comparisons. Explicit command-line switches override the
file. The export workflow also accepts repository variables, which take
precedence over the corresponding file settings.

## GitHub exports

The [quick start](../README.md#github-setup) assumes your default branch is
`main`. Substitute its name if needed. The Action runs on Linux with Bash,
Git and Python 3.10+ and installs MmaDiff in a temporary virtual environment.
Use `actions/setup-python` first on runners without a suitable Python.
The examples follow `@v1`. Pin the Action to a reviewed commit containing
both modes for reproducible runs.

| Action input | Default | Purpose |
|---|---|---|
| `mode` | `review` | Use `review` on pull requests or `sync` on branch pushes and manual runs. |
| `output-dir` | `text` | Relative destination on the generated branch, for sync only. |
| `include-outputs` | unset | Review includes saved results and sync omits them by default. Use `false` to hide saved results and diagnostics. |
| `fingerprints` | unset | Use `false` to show full graphics source. |
| `exclude` | empty | Skip repository-relative paths or globs, one per line. |

Sync needs `contents: write` and checkout credentials. Reserve generated
branch names for MmaDiff. Sync ignores its own generated branches and skips
stale checkouts. For frequent pushes, use the copyable workflow below with
per-branch concurrency.

Starting in v1.2, the copyable workflow listens for branch deletion. It removes
the corresponding `mmadiff/<branch>` mirror only if the source is still absent
at the last check and the tip matches the generated commit for that branch.
It preserves `MmaDiff`. Refresh older workflow copies to opt in. The delete
step uses the v1 Action independently of the converter pin.

### Copyable workflow

To install the configurable all-branch workflow from the repository root,
run the following once instead of adding the quick start.

```sh
mkdir -p .github/workflows
curl -fsSL https://raw.githubusercontent.com/Jdinis8/MmaDiff/v1/.github/workflows/mmadiff.yml -o .github/workflows/mmadiff.yml
git add .github/workflows/mmadiff.yml
git commit -m "Enable notebook diffs"
git push
```


The workflow publishes only `.txt` files under `text/`. The first sync after
an upgrade replaces the generated snapshot and preserves earlier commits.
A single push with several commits produces a combined diff.

## Optional settings

For the copyable workflow, open **Settings → Secrets and variables → Actions → Variables**.
After changing a variable, run **Actions → Sync notebook diffs → Run workflow**
to apply it without editing a notebook.

| Repository variable | Default | Effect |
|---|---|---|
| `MMADIFF_SYNC` | `true` | Set to `false` to pause publishing. |
| `MMADIFF_OUTPUT_DIR` | unset | Override `text/` with a relative directory, e.g. `docs/notes`. |
| `MMADIFF_EXCLUDE` | empty | Skip repository-relative paths or globs, one per line, e.g. `archive/*`. |
| `MMADIFF_OUTPUTS` | unset | Set to `true` to include results in text exports or `false` to omit results and diagnostics. |
| `MMADIFF_FINGERPRINTS` | `true` | Set to `false` for full graphics source instead of compact hashes. |
| `MMADIFF_REF` | `v1` | MmaDiff version installed by other repositories. Use a reviewed commit ID to pin the converter. |

The default branch publishes to `MmaDiff`. Other branches have independent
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
mmadiff sync --output-dir docs/notes --exclude 'archive/*' --no-outputs
```

Repeat `--exclude` for multiple patterns. Local sync reads working copies of tracked notebooks, omits saved
outputs by default and leaves staging and committing to you. Add new notebooks to Git
before running it. Edit the notebook as the source of truth. Generated files
carry a marker so sync can update them and remove obsolete tracked copies
after renames or deletions. It refuses to replace unmarked files.

## Review a pull request on GitHub

Save this as `.github/workflows/notebooks.yml`. The full checkout supplies
both sides of the comparison. Review requires only read access.

```yaml
name: Notebook review
on: pull_request
permissions:
  contents: read
jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
          persist-credentials: false
      - uses: Jdinis8/MmaDiff@v1
        with:
          mode: review
```

Open the pull request's **Checks** tab, select **Notebook review**, then open
the workflow run summary. The preview shows changes to `.nb` files since the
branches diverged. Download **notebook-review** from the run's artifacts for
the full text diff. The preview is limited to 128 KiB and the artifact is
kept for seven days.

For the configurable version, copy [notebooks.yml](../.github/workflows/notebooks.yml)
to `.github/workflows/notebooks.yml`. It uses the same output, fingerprint and
exclusion variables. The external action follows `Jdinis8/MmaDiff@v1`;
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

For other comparisons, pick one of these commands.

```sh
mmadiff diff HEAD~5 HEAD            # Compare two snapshots
mmadiff diff --working              # Unstaged edits in tracked notebooks
mmadiff diff --staged               # Changes ready to commit
mmadiff diff --stat                 # Cell counts for the last commit
mmadiff diff --file notes.nb --section "Radial motion"
```

Combine `--stat`, `--file` and `--section` with any comparison. The file path
is relative to the current directory. A heading matches its complete title
ignoring case, including all subsections and repeated matches. Counts refer
to the selected view. For counts, a rename appears as a deletion and an addition.

To use Git's own commands, enable the driver once per clone.

```sh
mmadiff init
git diff -- '*.nb'
git diff --cached -- '*.nb'
```

After upgrading, rerun `mmadiff init` to show the nearest preceding heading
in Git hunk headers. Existing custom `diff.mmadiff.xfuncname` patterns are preserved.

Each changed file in `mmadiff diff` and Actions reviews gets a short summary.
Numbers count visible cells from one. Exact matches are paired first. Between
unchanged cells, remaining cells of the same style are paired in order as
edits. This is an estimate. Duplicates and simultaneous edits can make
alignment ambiguous. Only unique unchanged cells get possible move hints.

For Input or Code cells of at least 48 characters, a review can show up to
three short changes on matching lines, such as
`Cell 3: "2.75" → "2.95"`. It checks the first five edits and displays up to
five moves per file. The full patch remains available. Generated text and
ordinary `git diff` stay free of annotations.

Limits appear as `∫[0 … ∞]` or `∑[i = 1 … n]`. Simple paired scripts use
`T_{μ}^{ν}` to preserve their positions. Stored interpretation expressions
still take precedence over decorative labels.

RowBox expressions wrap by structure, so renaming a variable usually leaves
neighboring lines alone. At the outermost eligible depth the formatter looks
for two semicolons, four commas or four binary plus/minus signs, in that order.
Explicit line breaks take precedence.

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
If init installed the heading pattern, run `git config --local --unset diff.mmadiff.xfuncname`.
If init added `*.nb diff=mmadiff` to `.git/info/attributes`, remove that line as well.
The local setting has no effect on GitHub's web diff.

## Convert a notebook

From the repository root, try the following commands after installation.

```sh
mmadiff convert tests/notebooks/basics.nb
mmadiff convert tests/notebooks/orbit.nb -o orbit.txt
```

Without `-o`, the command prints the text to the terminal. The orbit example
includes `n = Sqrt[(G M)/a^3]`. To get the same text from Python, use

```python
from mmadiff.notebook import read_notebook
from mmadiff.sync import render_file

cells = read_notebook("tests/notebooks/orbit.nb")
print(render_file(cells), end="")
```

The converter handles headings, inline math, fractions, powers, roots and
subscripts. For supported interpreted expressions such as xAct tensors, it
uses the stored expression, so changes to indices remain visible.
Long rows break at operators or argument boundaries so edits to individual
terms are easier to find in Git.

### Read mathematical notation

Text exports and Git reviews use Unicode for script and double-struck
letters (`ℒ`, `ℝ`), primes (`f′`, `f″`) and accents (`ẋ`, `n̂`).
Arrows on single letters appear as `v⃗`. Longer bases keep the explicit
`Overscript[xy, →]` form. A derivative such as `Derivative[2][f][x]` reads
`f″[x]`. For mixed derivatives, `ψ⁽⁰,²⁾[θ, φ]` means two derivatives with
respect to the second argument. Ordinary powers still use `^`.

Simple subscripts appear as `x₁`, `S_eff` or `∂_μ`. Compound indices stay explicit,
as in `Subscript[x, i + 1]`. Powers use `^` and preserve grouping.

In formula rows, `×` denotes a cross product and `*` denotes explicit
multiplication. Rules appear as `->` and `:>`. Invisible multiplication
and spacing characters become ordinary spaces. Use `--raw` to inspect
the original named characters when two expressions look alike.

### Review unsupported expressions

If one nested expression is unsupported, MmaDiff keeps the surrounding code
and marks the expression with a short SHA-256 fingerprint. When it cannot
isolate the expression, the fingerprint covers the cell. Use `--raw` for fallback source
and the original expressions for visible graphics.

```sh
mmadiff convert notebook.nb --raw -o review.txt
mmadiff textconv --raw notebook.nb
mmadiff sync --raw
```

Use `inspect --json` for the original content of every cell. A changed fingerprint
signals a difference in source, which can include formatting. The first sync
after a converter update may change files even when their notebooks are unchanged.

### Check conversion coverage

```sh
mmadiff convert tests/notebooks/orbit.nb --report -o orbit.txt 2> report.json
```

The JSON report goes to standard error. It counts all cells, omitted cells,
graphics and rendered cells (including fingerprints), and lists each cell
fallback by path, style and reason. The `partials` list identifies rendered cells
with unsupported nested boxes and records each box’s reason and fingerprint.
The counts measure formatting coverage, not algebraic equivalence.

The formatter handles ordinary arithmetic precedence, explicit line breaks,
rectangular grids, common matrix wrappers, Mathematica messages and some
legacy box syntax. For example, the orbit input becomes `n = Sqrt[(G M)/a^3]`.
Compound fractions keep explicit grouping, e.g. `(a + b)/(c + d)`. Short decimal
literals omit a lone machine precision marker. Explicit precision and accuracy
remain visible. Use `--raw` for the original number tokens. Use `inspect --json` to compare original box contents
or `git diff --no-textconv` to audit the full notebook, including options.

### Review graphics changes

Text exports keep plotting commands and skip saved graphics by default.
Set `include_outputs = true` to see the same short SHA-256 fingerprints
for saved graphics that local Git diffs show. A change to the underlying expression, including
formatting or compressed data, changes its fingerprint even if the image
looks identical. Use `--no-fingerprints` to show full graphics source.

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


## Compare two files

Run `mmadiff compare old.nb new.nb` anywhere, including outside a Git repository.
Add `--stat` for counts, `--section "Gravity"` to narrow the review or
`--no-outputs` to ignore saved results. Both files stay unchanged.

For a side-by-side Git review before committing, use the [VS Code extension](../vscode/README.md).
