#!/usr/bin/env bash
# GitHub runs delete workflows on the default branch. Use the event's ref.
set -euo pipefail
[[ "$GITHUB_EVENT_NAME" == delete && "$DELETED_TYPE" == branch ]] || exit 0
case "$DELETED_REF" in
  ""|"$DEFAULT_BRANCH"|MmaDiff|mmadiff/*) exit 0 ;;
esac
git check-ref-format "refs/heads/$DELETED_REF"
target="refs/heads/mmadiff/$DELETED_REF"
existing=$(git ls-remote --heads origin "$target")
[[ -n "$existing" ]] || exit 0
read -r oid ref <<< "$existing"
[[ "$ref" == "$target" ]] || exit 0
git fetch --no-tags --depth=1 origin "$target"
if [[ "$(git log -1 --format=%b "$oid")" != "MmaDiff-Source: $DELETED_REF" ||
      "$(git log -1 --format=%ae "$oid")" != '41898282+github-actions[bot]@users.noreply.github.com' ||
      ! "$(git log -1 --format=%s "$oid")" =~ ^Sync\ notebooks\ for\ [0-9a-f]{40}\ /\ [0-9a-f]{64}$ ]]; then
  echo "Skipping unrelated history."
  exit 0
fi
# Preserve a recreated source or a mirror updated during the check.
live=$(git ls-remote --heads origin "refs/heads/$DELETED_REF")
[[ -z "$live" ]] || exit 0
git push --force-with-lease="$target:$oid" origin ":$target"
