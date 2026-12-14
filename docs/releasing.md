# Releasing MmaDiff 0.1.0

## Verify the candidate

1. Check the version in `setup.cfg`. Review `git status --short` and include the new Python modules, tests, docs, `MANIFEST.in` and the packaged workflow. Keep the copy in `src/mmadiff/mmadiff.yml` identical to `.github/workflows/mmadiff.yml`. The test suite checks for drift.
2. Push the release commit and wait for the Linux, macOS, Windows, lint and distribution checks. Verify the plain-text diff in the workflow summary on a notebook change.
3. Download **python-distributions** from that exact commit's Tests run. Extract its two files into an empty `dist/` directory. Install the wheel in a fresh environment and try `mmadiff diff` on a notebook commit. The wheel must include the GitHub template.

To reproduce the automated build from a clean checkout, use a fresh virtual environment.

```sh
python -m pip install build twine
python -m build
python -m twine check --strict dist/*
python -m pip install dist/*.whl
python -m pip check
python -m unittest discover -s tests
```

## Publish manually

Confirm that you can publish the `mmadiff` project on PyPI. Check the filenames, version and contents before uploading. The repository's CI only builds and tests.

1. Create the annotated tag `v0.1.0` at the verified commit and push that tag. Use it for the GitHub release and attach the tested wheel and source archive.
2. From the directory containing the verified `dist/`, run `python -m twine upload dist/*` with your PyPI credentials. Keep credentials out of the repository.
3. In a new environment, install `mmadiff==0.1.0` from PyPI. Verify `mmadiff --version`, `mmadiff diff` and `mmadiff init --github` in a disposable clone.
4. Once installation is confirmed, put `pipx install mmadiff` first in the README. Users who prefer a fixed converter can set `MMADIFF_REF` to the tag or full commit ID. The optional PR action can use `Jdinis8/MmaDiff@v0.1.0`.

If a published release needs a correction, increment the version and build a new distribution.
