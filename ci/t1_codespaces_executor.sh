#!/usr/bin/env bash
set -Eeuo pipefail

REPO="michaels7482-commits/11"
ISSUE="11"
TARGET_BRANCH="exec/t1-e5535c8fed8984402e19840c96571495946f0332"
TARGET_SHA="e5535c8fed8984402e19840c96571495946f0332"
TARGET_TREE="0403490192c27a1f6b2a5edd6d0573180b13cdc4"
PASS_BRANCH="evidence/t1-codespaces-pass-${TARGET_SHA}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
ROOT="$(git rev-parse --show-toplevel)"
T1DIR="/tmp/sos-t1-${TARGET_SHA}"
EVDIR="/tmp/sos-t1-evidence-${STAMP}"
LOG="/tmp/t1-preflight-${TARGET_SHA}-${STAMP}.log"
RECEIPT="/tmp/t1-receipt-${TARGET_SHA}-${STAMP}.json"
COMMENT="/tmp/t1-comment-${TARGET_SHA}-${STAMP}.md"

cd "$ROOT"

need() { command -v "$1" >/dev/null 2>&1 || { echo "T1_EXECUTOR_FAIL missing_command=$1" >&2; exit 2; }; }
need git
need python3
need sha256sum

# Never execute twice after an immutable PASS receipt exists.
if git ls-remote --exit-code --heads origin "refs/heads/${PASS_BRANCH}" >/dev/null 2>&1; then
  echo "T1_EXECUTOR_NOOP pass_evidence_already_exists branch=${PASS_BRANCH}"
  exit 0
fi

git fetch --force origin "${TARGET_BRANCH}"
FETCHED="$(git rev-parse FETCH_HEAD)"
[ "$FETCHED" = "$TARGET_SHA" ] || { echo "T1_EXECUTOR_FAIL fetched_sha=$FETCHED expected=$TARGET_SHA" >&2; exit 3; }

rm -rf "$T1DIR" "$EVDIR"
git worktree prune || true
git worktree add --detach "$T1DIR" "$TARGET_SHA"
cd "$T1DIR"

ACTUAL_SHA="$(git rev-parse HEAD)"
ACTUAL_TREE="$(git rev-parse HEAD^{tree})"
[ "$ACTUAL_SHA" = "$TARGET_SHA" ] || { echo "T1_EXECUTOR_FAIL sha=$ACTUAL_SHA expected=$TARGET_SHA" >&2; exit 4; }
[ "$ACTUAL_TREE" = "$TARGET_TREE" ] || { echo "T1_EXECUTOR_FAIL tree=$ACTUAL_TREE expected=$TARGET_TREE" >&2; exit 5; }
[ -z "$(git status --porcelain)" ] || { echo "T1_EXECUTOR_FAIL dirty_exact_worktree" >&2; exit 6; }

echo "T1_EXECUTOR_BEGIN source_sha=$ACTUAL_SHA source_tree=$ACTUAL_TREE"
set +e
python3 tools/preflight_all.py 2>&1 | tee "$LOG"
RC=${PIPESTATUS[0]}
set -e

RESULT="FAIL"
if [ "$RC" -eq 0 ] && grep -Fq "PREFLIGHT PASS: all static product/release gates passed" "$LOG"; then
  RESULT="PASS"
fi
LOG_SHA256="$(sha256sum "$LOG" | awk '{print $1}')"
FINISHED="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

python3 - "$RECEIPT" "$RESULT" "$RC" "$ACTUAL_SHA" "$ACTUAL_TREE" "$LOG_SHA256" "$FINISHED" <<'PY'
import json, sys
path, result, rc, sha, tree, log_sha, finished = sys.argv[1:]
obj = {
    "schemaVersion": 1,
    "gate": "T1_STATIC_PREFLIGHT",
    "executor": "github-codespaces",
    "result": result,
    "exitCode": int(rc),
    "sourceSha": sha,
    "sourceTree": tree,
    "logSha256": log_sha,
    "finishedAtUtc": finished,
    "command": "python3 tools/preflight_all.py",
    "promotionClaimed": False,
}
with open(path, "w", encoding="utf-8") as f:
    json.dump(obj, f, indent=2, sort_keys=True)
    f.write("\n")
PY

cd "$ROOT"
if [ "$RESULT" = "PASS" ]; then
  EVIDENCE_BRANCH="$PASS_BRANCH"
else
  EVIDENCE_BRANCH="evidence/t1-codespaces-fail-${TARGET_SHA}-${STAMP}"
fi

git worktree add -b "$EVIDENCE_BRANCH" "$EVDIR" "$TARGET_SHA"
mkdir -p "$EVDIR/evidence/t1"
cp "$LOG" "$EVDIR/evidence/t1/preflight.log"
cp "$RECEIPT" "$EVDIR/evidence/t1/receipt.json"
cd "$EVDIR"
git config user.name "SOS T1 Executor"
git config user.email "michaels7482-commits@users.noreply.github.com"
git add evidence/t1/preflight.log evidence/t1/receipt.json
git commit -m "evidence: T1 ${RESULT} for ${TARGET_SHA}"
git push origin "HEAD:refs/heads/${EVIDENCE_BRANCH}"

cat > "$COMMENT" <<EOF
## T1 Codespaces execution — ${RESULT}
- exact source SHA: \`${ACTUAL_SHA}\`
- exact source tree: \`${ACTUAL_TREE}\`
- command: \`python3 tools/preflight_all.py\`
- exit code: \`${RC}\`
- log SHA256: \`${LOG_SHA256}\`
- immutable evidence branch: \`${EVIDENCE_BRANCH}\`
- finished UTC: \`${FINISHED}\`

Promotion is not claimed by this receipt. T1 may advance only when RESULT=PASS and the exact SHA/tree match the pinned candidate.
EOF

if command -v gh >/dev/null 2>&1; then
  gh issue comment "$ISSUE" --repo "$REPO" --body-file "$COMMENT" || true
fi

echo "T1_EXECUTOR_RESULT=${RESULT}"
echo "T1_EVIDENCE_BRANCH=${EVIDENCE_BRANCH}"
if [ "$RESULT" != "PASS" ]; then
  exit "$RC"
fi
