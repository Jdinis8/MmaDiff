# MmaDiff

Review Mathematica notebooks as plain-text Git diffs. Exports keep headings,
prose and inputs, skipping metadata and saved results by default.

## GitHub setup

Enable GitHub Actions and allow the workflow to write to the **MmaDiff** branch.
Run once from your repository root on the default branch. No local install required.

```sh
mkdir -p .github/workflows
curl -fsSL https://raw.githubusercontent.com/Jdinis8/MmaDiff/main/.github/workflows/mmadiff.yml -o .github/workflows/mmadiff.yml
git add .github/workflows/mmadiff.yml
git commit -m "Enable notebook diffs"
git push
```

Push `.nb` files as usual. Open **Actions → Sync notebook diffs** to see changes,
or browse `text/` on the automatically created **MmaDiff** branch.

## Local use (optional)

With Python 3.10+, Git and pipx installed, run

```sh
pipx install git+https://github.com/Jdinis8/MmaDiff.git
mmadiff diff                       # Review the latest commit
mmadiff init                       # Enable git diff and git show in this clone
mmadiff convert notes.nb -o notes.txt
mmadiff sync                       # Export tracked notebooks to text/
```

## Example

A coefficient change in `mmadiff diff` or an Actions review looks like this.

```diff
Cells: 1 modified
Cell 1: "2.75" → "2.95"
-energy = kineticEnergy + 2.75 * potentialEnergy[separation]
+energy = kineticEnergy + 2.95 * potentialEnergy[separation]
```

[Upgrade from v0.1.0](https://github.com/Jdinis8/MmaDiff/blob/main/CHANGELOG.md) ·
[Settings and examples](https://github.com/Jdinis8/MmaDiff/blob/main/docs/guide.md)
