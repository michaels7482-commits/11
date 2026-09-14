#!/usr/bin/env bash
set -euo pipefail

# Diagnostic publication only. This helper must never create promotion-eligible
# evidence and must never mutate the frozen product RC or controller branch.
if [ "$#" -ne 9 ]; then
  echo "FAILURE_EVIDENCE_PUBLISH_FAIL: expected 9 arguments" >&2
  exit 2
fi

RC_REF="$1"
RC_SHA="$2"
RC_TREE="$3"
CONTROLLER_HEAD="$4"
ORIGINAL_EXIT="$5"
RC_WT="$6"
DIST="$7"
BOOTSTRAP_LOG="$8"
STATUS_FILE="$9"
ROOT="$(git rev-parse --show-toplevel 2>/dev/null || true)"

[ -n "$ROOT" ] || { echo "FAILURE_EVIDENCE_PUBLISH_FAIL: no repository root" >&2; exit 3; }
[[ "$RC_SHA" =~ ^[0-9a-f]{40}$ ]] || { echo "FAILURE_EVIDENCE_PUBLISH_FAIL: invalid RC SHA" >&2; exit 4; }
[[ "$CONTROLLER_HEAD" =~ ^[0-9a-f]{40}$ ]] || { echo "FAILURE_EVIDENCE_PUBLISH_FAIL: invalid controller SHA" >&2; exit 5; }
[ "$ORIGINAL_EXIT" != "0" ] || { echo "FAILURE_EVIDENCE_PUBLISH_SKIP: build succeeded"; exit 0; }
[ -s "$STATUS_FILE" ] || { echo "FAILURE_EVIDENCE_PUBLISH_FAIL: status file missing" >&2; exit 6; }

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
RAW_RUN_ID="${CODESPACE_NAME:-codespace}-${STAMP}-$$"
RUN_ID="$(printf '%s' "$RAW_RUN_ID" | tr -c 'A-Za-z0-9._-' '-')"
FAIL_BRANCH="evidence/sos-codespaces-failure-${RC_SHA}-${RUN_ID}"
if git -C "$ROOT" ls-remote --exit-code --heads origin "refs/heads/$FAIL_BRANCH" >/dev/null 2>&1; then
  FAIL_BRANCH="${FAIL_BRANCH}-${RANDOM}"
fi

PUB_WT="/tmp/sos-failure-publish-${RUN_ID}"
LOCAL_BRANCH="sos-failure-${RUN_ID}"
rm -rf "$PUB_WT"

cleanup_failure_publisher() {
  set +e
  git -C "$ROOT" worktree remove --force "$PUB_WT" >/dev/null 2>&1 || true
  git -C "$ROOT" branch -D "$LOCAL_BRANCH" >/dev/null 2>&1 || true
  rm -rf "$PUB_WT"
}
trap cleanup_failure_publisher EXIT

git -C "$ROOT" worktree add --detach "$PUB_WT" "$CONTROLLER_HEAD" >/dev/null
(
  cd "$PUB_WT"
  git switch --orphan "$LOCAL_BRANCH" >/dev/null
  git rm -rf . >/dev/null 2>&1 || true
  git clean -fdx >/dev/null 2>&1 || true

  cp "$STATUS_FILE" FAILURE_STATUS.txt
  if [ -s "$BOOTSTRAP_LOG" ]; then cp "$BOOTSTRAP_LOG" BOOTSTRAP_LOG.txt; fi

  # Only diagnostic text/JSON evidence is copied. Never publish partial APK/AAB
  # from a failed build because failure evidence is not promotion evidence.
  for pair in \
    "status.txt:BUILD_STATUS.txt" \
    "build.log:BUILD_LOG.txt" \
    "SOURCE_COMMIT.txt:SOURCE_COMMIT.txt" \
    "REPRODUCIBILITY.txt:REPRODUCIBILITY.txt" \
    "ARTIFACT_VERIFICATION.json:ARTIFACT_VERIFICATION.json" \
    "APK_BADGING.txt:APK_BADGING.txt" \
    "APK_SIGNATURE.txt:APK_SIGNATURE.txt" \
    "ARTIFACT_METADATA.txt:ARTIFACT_METADATA.txt" \
    "NATIVE_LIBS_16KB_GATE.txt:NATIVE_LIBS_16KB_GATE.txt" \
    "ZIPALIGN_16KB.txt:ZIPALIGN_16KB.txt"; do
    src="${pair%%:*}"
    dst="${pair#*:}"
    if [ -s "$DIST/$src" ]; then cp "$DIST/$src" "$dst"; fi
  done

  cat > FAILURE_MANIFEST.txt <<EOF
kind=diagnostic-failure-evidence
result=FAIL
promotion_eligible=0
p4_pass=0
source_ref=$RC_REF
source_sha=$RC_SHA
root_tree=$RC_TREE
controller_head=$CONTROLLER_HEAD
original_exit_code=$ORIGINAL_EXIT
run_id=$RUN_ID
partial_artifacts_published=0
EOF

  git config user.name "SOS Codespaces Evidence"
  git config user.email "sos-codespaces-evidence@users.noreply.github.com"
  git add -A
  git commit -m "evidence: Codespaces failure for ${RC_SHA}" >/dev/null
  git push origin "$LOCAL_BRANCH:refs/heads/$FAIL_BRANCH" >/dev/null
)

echo "CODESPACES_FAILURE_EVIDENCE_PUBLISHED branch=$FAIL_BRANCH source_sha=$RC_SHA promotion_eligible=0"
