#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"

HEAD_SHA="$(git rev-parse HEAD)"
ACTUAL_REF="$(git symbolic-ref --quiet --short HEAD 2>/dev/null || true)"
EXPECTED_SHA="${SOS_EXPECTED_RELEASE_SHA:-${GITHUB_SHA:-}}"
EXPECTED_REF="${SOS_EXPECTED_RELEASE_REF:-${GITHUB_REF_NAME:-}}"

if [ -z "$EXPECTED_SHA" ]; then
  echo "RELEASE_SOURCE_FAIL: protected release requires an explicit expected source SHA" >&2
  exit 83
fi
if [ "$HEAD_SHA" != "$EXPECTED_SHA" ]; then
  echo "RELEASE_SOURCE_FAIL: checkout HEAD $HEAD_SHA != expected release SHA $EXPECTED_SHA" >&2
  exit 84
fi

if [ -z "$EXPECTED_REF" ]; then
  echo "RELEASE_SOURCE_FAIL: protected release requires an explicit frozen RC ref" >&2
  exit 85
fi
case "$EXPECTED_REF" in
  build/sos-rc-*) ;;
  *)
    echo "RELEASE_SOURCE_FAIL: signed release is allowed only from frozen build/sos-rc-* refs; got '$EXPECTED_REF'" >&2
    exit 86
    ;;
esac

if [[ ! "$EXPECTED_REF" =~ ^build/sos-rc-.*-([0-9a-f]{7,40})$ ]] && [[ ! "$EXPECTED_REF" =~ ^build/sos-rc-([0-9a-f]{7,40})$ ]]; then
  echo "RELEASE_SOURCE_FAIL: frozen RC ref must end with a 7-40 character source SHA prefix: $EXPECTED_REF" >&2
  exit 87
fi
RC_PREFIX="${BASH_REMATCH[1]}"
if [[ "$HEAD_SHA" != "$RC_PREFIX"* ]]; then
  echo "RELEASE_SOURCE_FAIL: frozen RC name encodes $RC_PREFIX but checkout HEAD is $HEAD_SHA" >&2
  exit 88
fi

if [ -n "$ACTUAL_REF" ] && [ "$ACTUAL_REF" != "$EXPECTED_REF" ]; then
  echo "RELEASE_SOURCE_FAIL: checked-out branch '$ACTUAL_REF' != expected frozen RC '$EXPECTED_REF'" >&2
  exit 89
fi

SOURCE_TREE_STATUS="$(git status --porcelain=v1 --untracked-files=all)"
if [ -n "$SOURCE_TREE_STATUS" ]; then
  echo "RELEASE_SOURCE_FAIL: signed release source tree is not clean" >&2
  printf '%s\n' "$SOURCE_TREE_STATUS" >&2
  exit 90
fi

printf 'RELEASE_SOURCE_PASS head=%s ref=%s rc_prefix=%s clean_tree=PASS\n' "$HEAD_SHA" "$EXPECTED_REF" "$RC_PREFIX"
