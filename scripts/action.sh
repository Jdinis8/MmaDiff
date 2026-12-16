#!/usr/bin/env bash
set -euo pipefail

fail() {
  echo "::error::$1" >&2
  exit 1
}

case "$MODE" in
  review)
    [[ "$GITHUB_EVENT_NAME" == pull_request ]] || fail "Review requires a pull_request event."
    [[ "$BASE_SHA" =~ ^[0-9a-f]{40}$ && "$HEAD_SHA" =~ ^[0-9a-f]{40}$ ]] ||
      fail "Review requires pull request base and head commits."
    git merge-base "$BASE_SHA" "$HEAD_SHA" >/dev/null 2>&1 ||
      fail "Review requires actions/checkout with fetch-depth: 0."
    ;;
  sync)
    if [[ "$GITHUB_EVENT_NAME" == delete ]]; then
      exec bash "$GITHUB_ACTION_PATH/scripts/cleanup.sh"
    fi
    case "$GITHUB_EVENT_NAME" in
      push|workflow_dispatch) ;;
      *) fail "Sync requires a push or workflow_dispatch event." ;;
    esac
    [[ "$GITHUB_REF_TYPE" == branch && "${DELETED:-}" != true && -n "$DEFAULT_BRANCH" ]] ||
      fail "Sync requires a live branch."
    case "$GITHUB_REF_NAME" in
      MmaDiff|mmadiff/*) echo "Skipping generated branch."; exit 0 ;;
    esac
    # A queued run must never replace a newer snapshot with a stale checkout.
    latest=$(git ls-remote --exit-code --heads origin "refs/heads/$GITHUB_REF_NAME")
    if [[ "${latest%%$'\t'*}" != "$(git rev-parse HEAD)" ]]; then
      echo "Skipping stale checkout. Check out the current branch tip." >> "$GITHUB_STEP_SUMMARY"
      exit 0
    fi
    ;;
  *) fail "mode must be review or sync." ;;
esac

for flag in "$MMADIFF_OUTPUTS" "$MMADIFF_FINGERPRINTS"; do
  case "${flag,,}" in
    ""|true|false) ;;
    *) fail "include-outputs and fingerprints must be true or false." ;;
  esac
done

venv=$(mktemp -d "$RUNNER_TEMP/mmadiff.XXXXXXXX")
trap 'rm -rf -- "$venv"' EXIT
python -m venv "$venv"
source "$venv/bin/activate"
python -m pip install "$GITHUB_ACTION_PATH"
if [[ "$MODE" == review ]]; then
  export INCLUDE_OUTPUTS="${MMADIFF_OUTPUTS:-true}"
  export FINGERPRINTS="${MMADIFF_FINGERPRINTS:-true}"
  export EXCLUDE="$MMADIFF_EXCLUDE"
  python -I "$GITHUB_ACTION_PATH/scripts/review.py"
else
  bash "$GITHUB_ACTION_PATH/scripts/sync.sh"
fi
