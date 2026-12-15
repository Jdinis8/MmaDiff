set -euo pipefail
target="mmadiff/$GITHUB_REF_NAME"
if [[ "$GITHUB_REF_NAME" == "$DEFAULT_BRANCH" ]]; then
  target=MmaDiff
fi
ref="refs/heads/$target"
source_sha=$(git rev-parse HEAD)
marker="MmaDiff-Source: $GITHUB_REF_NAME"
parents=()
previous=""
existing=$(git ls-remote --heads origin "$ref")
if [[ -n "$existing" ]]; then
  git fetch --no-tags --depth=1 origin "$ref"
  candidate=$(git rev-parse FETCH_HEAD)
  if [[ "$(git log -1 --format=%b "$candidate")" == "$marker" ]]; then
    previous="$candidate"
    parents=(-p "$previous")
  else
    echo "Refusing to replace an unrelated branch: $target" >&2
    exit 1
  fi
fi

result=$(python -I -m mmadiff.mirror "$previous")
read -r tree key <<< "$result"
if [[ -n "$previous" && "$tree" == "$(git rev-parse "$previous^{tree}")" ]]; then
  echo "Notebook exports are unchanged." >> "$GITHUB_STEP_SUMMARY"
  echo "[View latest notebook commit]($GITHUB_SERVER_URL/$GITHUB_REPOSITORY/commit/$previous)" >> "$GITHUB_STEP_SUMMARY"
  exit 0
fi
commit=$(git -c user.name="github-actions[bot]" \
  -c user.email="41898282+github-actions[bot]@users.noreply.github.com" \
  commit-tree "$tree" "${parents[@]}" -m "Sync notebooks for $source_sha / $key" -m "$marker")
git push origin "$commit:$ref"
echo "[View notebook changes]($GITHUB_SERVER_URL/$GITHUB_REPOSITORY/commit/$commit)" >> "$GITHUB_STEP_SUMMARY"
