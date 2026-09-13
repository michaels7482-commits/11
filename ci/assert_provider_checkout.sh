#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"

HEAD_SHA="$(git rev-parse HEAD)"
ACTUAL_REF="$(git symbolic-ref --quiet --short HEAD 2>/dev/null || true)"
CANONICAL_BRANCH="candidate/sos-integrated-2026-09-12"

# Candidate-build isolation: production signing material must never be present in
# any ordinary/failover build worker. The protected signed-release path does not
# call this assertion script and is the only path allowed to receive these vars.
for secret_name in \
  RELEASE_STORE_FILE \
  RELEASE_STORE_PASSWORD \
  RELEASE_KEY_ALIAS \
  RELEASE_KEY_PASSWORD; do
  if [ -n "${!secret_name:-}" ]; then
    echo "PROVIDER_CHECKOUT_FAIL: release signing input '$secret_name' is present in a candidate build environment" >&2
    exit 78
  fi
done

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
pick_sha "appcircle" "${AC_GIT_COMMIT:-}"
pick_ref "${AC_GIT_BRANCH:-}"
pick_sha "semaphore" "${SEMAPHORE_GIT_SHA:-}"
pick_ref "${SEMAPHORE_GIT_BRANCH:-}"
# Buddy renamed BUDDY_EXECUTION_* variables to BUDDY_RUN_*; prefer the current
# names while retaining the legacy values as a compatibility fallback.
pick_sha "buddy" "${BUDDY_RUN_COMMIT:-${BUDDY_EXECUTION_REVISION:-}}"
pick_ref "${BUDDY_RUN_BRANCH:-${BUDDY_EXECUTION_BRANCH:-}}"

# Workers such as Codespaces may not expose provider ref variables. In that case,
# bind the contract to the checked-out Git ref itself instead of silently skipping it.
if [ -z "$EXPECTED_REF" ] && [ -n "$ACTUAL_REF" ]; then
  EXPECTED_REF="$ACTUAL_REF"
  PROVIDER="${PROVIDER}+git-ref"
fi

# A detached checkout has no branch identity to authorize. It is allowed only when
# a CI provider or an explicit caller supplied the exact SHA to be verified.
if [ -z "$ACTUAL_REF" ] && [ -z "$EXPECTED_REF" ] && [ -z "$EXPECTED_SHA" ]; then
  echo "PROVIDER_CHECKOUT_FAIL: detached checkout requires explicit expected SHA" >&2
  exit 80
fi

if [ -n "$EXPECTED_SHA" ] && [ "$HEAD_SHA" != "$EXPECTED_SHA" ]; then
  echo "PROVIDER_CHECKOUT_FAIL: git HEAD $HEAD_SHA != provider SHA $EXPECTED_SHA ($PROVIDER)" >&2
  exit 73
fi

if [ -n "$ACTUAL_REF" ] && [ -n "$EXPECTED_REF" ] && [ "$ACTUAL_REF" != "$EXPECTED_REF" ]; then
  echo "PROVIDER_CHECKOUT_FAIL: checked-out ref '$ACTUAL_REF' != expected ref '$EXPECTED_REF'" >&2
  exit 75
fi

if [ -n "$EXPECTED_REF" ]; then
  case "$EXPECTED_REF" in
    "$CANONICAL_BRANCH") ;;
    build/sos-rc-*)
      # Frozen RC names end with the source SHA prefix used when the branch was cut.
      # This catches a moved/mutated RC ref even when a provider does not supply its own SHA variable.
      if [[ "$EXPECTED_REF" =~ ^build/sos-rc-.*-([0-9a-f]{7,40})$ ]]; then
        RC_PREFIX="${BASH_REMATCH[1]}"
        if [[ "$HEAD_SHA" != "$RC_PREFIX"* ]]; then
          echo "PROVIDER_CHECKOUT_FAIL: frozen RC name encodes $RC_PREFIX but HEAD is $HEAD_SHA" >&2
          exit 76
        fi
      else
        echo "PROVIDER_CHECKOUT_FAIL: frozen RC branch must end with a 7-40 char SHA prefix: $EXPECTED_REF" >&2
        exit 77
      fi
      ;;
    *)
      echo "PROVIDER_CHECKOUT_FAIL: ref '$EXPECTED_REF' is not an approved SOS candidate/RC branch" >&2
      exit 74
      ;;
  esac
fi

# Exact-SHA means exact bytes. A tracked modification or an untracked source/resource
# can change the resulting APK/AAB while git HEAD still reports the approved SHA.
# Ignored local/tool outputs (for example dist/, app/build/ and local.properties)
# are intentionally excluded by git status and cannot contaminate the source truth.
SOURCE_TREE_STATUS="$(git status --porcelain=v1 --untracked-files=all)"
if [ -n "$SOURCE_TREE_STATUS" ]; then
  echo "PROVIDER_CHECKOUT_FAIL: checkout is not clean; exact-SHA artifact provenance would be invalid" >&2
  printf '%s\n' "$SOURCE_TREE_STATUS" >&2
  exit 79
fi

printf 'PROVIDER_CHECKOUT_PASS provider=%s head=%s ref=%s signing_isolation=PASS clean_tree=PASS\n' \
  "$PROVIDER" "$HEAD_SHA" "${EXPECTED_REF:-detached-with-explicit-sha-only}"
