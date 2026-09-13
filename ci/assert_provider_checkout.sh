#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"

HEAD_SHA="$(git rev-parse HEAD)"
ACTUAL_REF="$(git symbolic-ref --quiet --short HEAD 2>/dev/null || true)"
CANONICAL_BRANCH="candidate/sos-integrated-2026-09-12"
REQUIRE_FROZEN_RC="${SOS_REQUIRE_FROZEN_RC:-0}"

case "$REQUIRE_FROZEN_RC" in
  0|1) ;;
  *)
    echo "PROVIDER_CHECKOUT_FAIL: SOS_REQUIRE_FROZEN_RC must be 0 or 1" >&2
    exit 81
    ;;
esac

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

# P4 release-build/failover workers are stricter than ordinary candidate validation:
# they must build an immutable full-SHA RC branch, never the moving candidate branch.
if [ "$REQUIRE_FROZEN_RC" = "1" ]; then
  if [ -z "$EXPECTED_REF" ]; then
    echo "PROVIDER_CHECKOUT_FAIL: frozen-RC worker requires an explicit/checked-out RC ref" >&2
    exit 82
  fi
  case "$EXPECTED_REF" in
    build/sos-rc-*) ;;
    *)
      echo "PROVIDER_CHECKOUT_FAIL: frozen-RC worker refuses non-RC ref '$EXPECTED_REF'" >&2
      exit 82
      ;;
  esac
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
    "$CANONICAL_BRANCH")
      if [ "$REQUIRE_FROZEN_RC" = "1" ]; then
        echo "PROVIDER_CHECKOUT_FAIL: moving candidate branch is not allowed for frozen-RC P4 workers" >&2
        exit 82
      fi
      ;;
    build/sos-rc-*)
      # Frozen RC names must end with the complete 40-character source SHA.
      # This makes the branch identity itself an exact immutable binding even on
      # workers such as Codespaces that may not expose a provider SHA variable.
      if [[ "$EXPECTED_REF" =~ ^build/sos-rc-.*-([0-9a-f]{40})$ ]]; then
        RC_SHA="${BASH_REMATCH[1]}"
        if [ "$HEAD_SHA" != "$RC_SHA" ]; then
          echo "PROVIDER_CHECKOUT_FAIL: frozen RC name encodes full SHA $RC_SHA but HEAD is $HEAD_SHA" >&2
          exit 76
        fi
      else
        echo "PROVIDER_CHECKOUT_FAIL: frozen RC branch must end with the full 40-character source SHA: $EXPECTED_REF" >&2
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
SOURCE_TREE_STATUS="$(git status --porcelain=v1 --untracked-files=all)"
if [ -n "$SOURCE_TREE_STATUS" ]; then
  echo "PROVIDER_CHECKOUT_FAIL: checkout is not clean; exact-SHA artifact provenance would be invalid" >&2
  printf '%s\n' "$SOURCE_TREE_STATUS" >&2
  exit 79
fi

printf 'PROVIDER_CHECKOUT_PASS provider=%s head=%s ref=%s signing_isolation=PASS clean_tree=PASS full_sha_rc_binding=PASS frozen_rc_required=%s\n' \
  "$PROVIDER" "$HEAD_SHA" "${EXPECTED_REF:-detached-with-explicit-sha-only}" "$REQUIRE_FROZEN_RC"
