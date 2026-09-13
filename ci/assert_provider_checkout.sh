#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"

HEAD_SHA="$(git rev-parse HEAD)"
CANONICAL_BRANCH="candidate/sos-integrated-2026-09-12"

# Optional explicit values win when a provider/workflow supplies them.
EXPECTED_SHA="${SOS_EXPECTED_SOURCE_SHA:-}"
EXPECTED_REF="${SOS_EXPECTED_SOURCE_REF:-}"
PROVIDER="explicit"

pick_sha() {
  local provider="$1" value="$2"
  [ -n "$value" ] || return 0
  if [ -n "$EXPECTED_SHA" ] && [ "$EXPECTED_SHA" != "$value" ]; then
    echo "PROVIDER_CHECKOUT_FAIL: conflicting expected SHAs: $EXPECTED_SHA vs $value ($provider)" >&2
    exit 71
  fi
  EXPECTED_SHA="$value"
  PROVIDER="$provider"
}

pick_ref() {
  local value="$1"
  [ -n "$value" ] || return 0
  if [ -n "$EXPECTED_REF" ] && [ "$EXPECTED_REF" != "$value" ]; then
    echo "PROVIDER_CHECKOUT_FAIL: conflicting expected refs: $EXPECTED_REF vs $value" >&2
    exit 72
  fi
  EXPECTED_REF="$value"
}

# Detect the major zero-cost failover providers used by this repository.
pick_sha "github" "${GITHUB_SHA:-}"
pick_ref "${GITHUB_REF_NAME:-}"
pick_sha "circleci" "${CIRCLE_SHA1:-}"
pick_ref "${CIRCLE_BRANCH:-}"
pick_sha "buildkite" "${BUILDKITE_COMMIT:-}"
pick_ref "${BUILDKITE_BRANCH:-}"
pick_sha "gitlab" "${CI_COMMIT_SHA:-}"
pick_ref "${CI_COMMIT_REF_NAME:-}"
pick_sha "codemagic" "${CM_COMMIT:-}"
pick_ref "${CM_BRANCH:-}"
pick_sha "semaphore" "${SEMAPHORE_GIT_SHA:-}"
pick_ref "${SEMAPHORE_GIT_BRANCH:-}"
pick_sha "buddy" "${BUDDY_EXECUTION_REVISION:-}"
pick_ref "${BUDDY_EXECUTION_BRANCH:-}"

if [ -n "$EXPECTED_SHA" ] && [ "$HEAD_SHA" != "$EXPECTED_SHA" ]; then
  echo "PROVIDER_CHECKOUT_FAIL: git HEAD $HEAD_SHA != provider SHA $EXPECTED_SHA ($PROVIDER)" >&2
  exit 73
fi

if [ -n "$EXPECTED_REF" ]; then
  case "$EXPECTED_REF" in
    "$CANONICAL_BRANCH"|build/sos-rc-*) ;;
    *)
      echo "PROVIDER_CHECKOUT_FAIL: ref '$EXPECTED_REF' is not an approved SOS candidate/RC branch" >&2
      exit 74
      ;;
  esac
fi

printf 'PROVIDER_CHECKOUT_PASS provider=%s head=%s ref=%s\n' \
  "$PROVIDER" "$HEAD_SHA" "${EXPECTED_REF:-local-or-detached}"
