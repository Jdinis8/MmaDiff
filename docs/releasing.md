# Releasing MmaDiff

1. Match the version in `setup.cfg` and [CHANGELOG.md](../CHANGELOG.md). Run the [xAct checks](stress-results.md) and update the results.
2. Push the release commit. Verify all Tests jobs and the notebook sync on that commit.
3. Download its **python-distributions** artifact and extract it into an empty `dist/` directory. In a fresh virtual environment at the same commit, run

```sh
python -m pip install twine
python -m twine check --strict dist/*
python -m pip install dist/*.whl
python -m pip check
mmadiff --version
python -m unittest discover -s tests
```

4. Create a GitHub release at the verified commit with tag `v0.2.0`, the changelog entry and both tested distributions.
5. For optional PyPI publication, run `python -m twine upload dist/*` with the verified files. Check `pipx install mmadiff==0.2.0` in a clean environment before advertising PyPI installation.
