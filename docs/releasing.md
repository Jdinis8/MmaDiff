# Releasing MmaDiff

1. Match the version in `setup.cfg` and [CHANGELOG.md](../CHANGELOG.md). Run the [xAct checks](stress-results.md) and update the results.
2. Check any changed files under `tests/expected/` against the notebook and document intentional differences. Push the release commit. Verify all Tests jobs and the notebook sync on that commit.
3. Download its **python-distributions** artifact and extract it into an empty `dist/` directory. In a fresh virtual environment at the same commit, run

```sh
python -m pip install twine
python -m twine check --strict dist/*.whl dist/*.tar.gz
python -m pip install dist/*.whl
python -m pip check
mmadiff --version
python -m unittest discover -s tests
```

4. Create a GitHub release at the verified commit with tag `v1.2.1`, the changelog entry and both tested distributions. Attach the tested `mmadiff-1.2.1.vsix` from the editor job separately.

## GitHub Marketplace

After merging, use the verified `v1.2.1` release to list the Action.
The repository owner must accept the Marketplace Developer Agreement.
Select **Publish this Action to the GitHub Marketplace** when drafting the
release. Review the name, description and Git branch icon. Check both
examples against the released tag before promoting a moving `v1` alias.
Keep the `v1.2.1` tag immutable.

## Optional PyPI publication

Configure a PyPI trusted publisher for project `mmadiff`, owner `Jdinis8`,
repository `MmaDiff`, workflow `publish.yml` and environment `pypi`.
Restrict that GitHub environment to `main` and enable reviewer approval if available.

After checking the release files, manually run **Publish a GitHub release to PyPI**
on `main` with the release tag. It uploads the wheel and source archive attached
to that release. Pushing a tag or merging a PR alone never publishes a package.
Verify `pipx install mmadiff==1.2.1` in a clean environment before advertising PyPI installation.
