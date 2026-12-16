# Changelog

## 1.3.0

- Select two saved notebooks in VS Code Explorer to compare them without Git.
- Refresh open diffs when notebooks are saved or staged.
- Add Marketplace search terms, a real editor preview and release automation.

## 1.2.2

- Set public visibility in the VS Code Marketplace package.

## 1.2.1

- Restore the Git Source Control right-click menu in VS Code.
- Review a notebook directly from Explorer without selecting it twice.
- Install or update the VS Code extension from a direct VSIX download.

## 1.2.0

- Compare two files without Git using `mmadiff compare old.nb new.nb`.
- Review staged and unstaged notebooks side by side with the VS Code extension.
- Clean up generated feature branch mirrors on deletion in the updated workflow.
- Use the stable `@v1` Action in setup examples.

## 1.1.0

- Use one GitHub Action for `sync` on branch pushes and `review` on pull requests.
- Keep `review` as the default for existing users. Standalone sync workflows continue to work.
- Guard sync against deleted branches, generated branches and stale checkouts.

## 1.0.0

- Keep the existing commands, GitHub setup and plain-text defaults. No migration is needed from v0.5.0.
- Check complete Git and export output against versioned examples in CI.
- Define the [1.x compatibility policy](docs/guide.md#compatibility).

## 0.7.0

- Compare two revisions or review staged and unstaged notebook edits without setup.
- Limit the review to a file or section and use `--stat` for cell counts.

## 0.6.0

- Show up to three localized changes per formula, including edits on different lines.
- Put large matrices and piecewise cases on separate lines. Keep compact fractions, roots and higher derivatives readable.

## 0.5.0

- Summarize added, removed, edited and possibly moved cells in commit and Actions reviews.
- Show short token changes in long formulas alongside the complete diff.
- Compact integral and sum limits and paired indices in text exports.
- Reuse rendered cells within a review to avoid parsing notebooks twice.

## 0.4.0

- Show the nearest heading in Git hunk headers. Rerun `mmadiff init` in existing clones.
- Flag possible cell moves in `mmadiff diff` and Actions reviews while retaining the full diff.
- Normalize operator spacing and wrap long sums and lists by structure. The first sync after upgrading may reformat existing exports.

## 0.3.0

- Group compound fractions, separate comments from code and expand Unicode notation, including distinct phi variants.
- Hide redundant machine markers on short decimals while preserving precision and accuracy settings.

- Preserve surrounding code when an unsupported nested expression needs a fingerprint.
- Read legacy multiline inputs, fixed display labels, derivative tags and quoted box fragments.
- Show derivatives as `f″[x]` or `ψ⁽⁰,²⁾[θ, φ]` and vector arrows as `v⃗`.

## 0.2.0

- Notebook exports now produce only `.txt` files. They omit saved outputs, print logs and messages by default. Local Git diffs still show saved results.
- Mathematical notation now uses Unicode letters, hats, dots, primes and compact subscripts.
- Markdown and SVG export, `--markdown`, `--math-inputs`, `--graphics` and the Python `to_markdown` function have been removed.

### Upgrade from 0.1.0

- **GitHub** — If you installed MmaDiff as `.github/workflows/markdown.yml`, save any custom settings and run `git rm .github/workflows/markdown.yml` before the [setup commands](README.md#github-setup). Commit both changes together. The next sync replaces the generated snapshot and preserves earlier commits on `MmaDiff`.
- **Local** — Run `pipx upgrade mmadiff` if installed with pipx. Replace `-o notes.md` with `-o notes.txt`. Existing local files are untouched.
- **Settings** — The old `math_inputs` setting is ignored. Remove `include_outputs = true` to use the new export default.

## 0.1.0

Initial release with local Git integration and automatic notebook exports.
