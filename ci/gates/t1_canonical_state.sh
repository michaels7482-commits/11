#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"

EXPECTED_COMMIT="${1:?usage: ci/gates/t1_canonical_state.sh <expected-40-char-commit> <expected-40-char-tree>}"
EXPECTED_TREE="${2:?usage: ci/gates/t1_canonical_state.sh <expected-40-char-commit> <expected-40-char-tree>}"
OUT_DIR="${SOS_T1_EVIDENCE_DIR:-$ROOT/dist/t1}"
mkdir -p "$OUT_DIR"

[[ "$EXPECTED_COMMIT" =~ ^[0-9a-f]{40}$ ]] || { echo "T1_CANONICAL_FAIL: expected commit must be full 40-char lowercase hex" >&2; exit 2; }
[[ "$EXPECTED_TREE" =~ ^[0-9a-f]{40}$ ]] || { echo "T1_CANONICAL_FAIL: expected tree must be full 40-char lowercase hex" >&2; exit 2; }

ACTUAL_COMMIT="$(git rev-parse HEAD)"
ACTUAL_TREE="$(git rev-parse 'HEAD^{tree}')"
ACTUAL_REF="$(git symbolic-ref --quiet --short HEAD 2>/dev/null || echo detached)"
FAILS=0

record_fail() {
  printf 'FAIL  %-28s %s\n' "$1" "$2" >&2
  FAILS=$((FAILS + 1))
}
record_pass() {
  printf 'PASS  %-28s %s\n' "$1" "$2"
}

[ "$ACTUAL_COMMIT" = "$EXPECTED_COMMIT" ] \
  && record_pass commit "$ACTUAL_COMMIT" \
  || record_fail commit "expected=$EXPECTED_COMMIT actual=$ACTUAL_COMMIT"

[ "$ACTUAL_TREE" = "$EXPECTED_TREE" ] \
  && record_pass tree "$ACTUAL_TREE" \
  || record_fail tree "expected=$EXPECTED_TREE actual=$ACTUAL_TREE"

# dist/ is ignored by the canonical repository, so writing this gate's own receipt
# cannot make the source tree dirty. Every tracked/untracked source change still fails.
DIRTY_BEFORE="$(git status --porcelain=v1 --untracked-files=all)"
if [ -z "$DIRTY_BEFORE" ]; then
  record_pass worktree_before clean
else
  printf '%s\n' "$DIRTY_BEFORE" > "$OUT_DIR/dirty_worktree_before.txt"
  record_fail worktree_before "dirty; see dist/t1/dirty_worktree_before.txt"
fi

# Ignored generated Android/JVM binaries are not visible to git status but can poison
# release reasoning or be accidentally reused. T1 requires them absent before refreeze.
STALE="$(git ls-files --others --ignored --exclude-standard \
  | grep -E '\.(apk|aab|aar|jar|dex|so)$' || true)"
if [ -z "$STALE" ]; then
  record_pass stale_artifacts none
else
  printf '%s\n' "$STALE" > "$OUT_DIR/stale_artifacts.txt"
  record_fail stale_artifacts "present; see dist/t1/stale_artifacts.txt"
fi

if [ -f .gitmodules ]; then
  SUBMODULE_STATUS="$(git submodule status --recursive || true)"
  printf '%s\n' "$SUBMODULE_STATUS" > "$OUT_DIR/submodules.txt"
  BAD_SUBMODULES="$(printf '%s\n' "$SUBMODULE_STATUS" | grep -E '^[+-]' || true)"
  [ -z "$BAD_SUBMODULES" ] \
    && record_pass submodules pinned_clean \
    || record_fail submodules "unpinned/dirty; see dist/t1/submodules.txt"
else
  record_pass submodules none
fi

# The repository deliberately does not use a Gradle wrapper as its canonical toolchain
# contract. Do not invent wrapper/verification-metadata requirements here. Delegate all
# project-specific source/toolchain invariants to the already-canonical static preflight.
set +e
python3 tools/preflight_all.py > "$OUT_DIR/preflight.log" 2>&1
PREFLIGHT_RC=$?
set -e
if [ "$PREFLIGHT_RC" -eq 0 ]; then
  record_pass static_preflight PASS
else
  record_fail static_preflight "rc=$PREFLIGHT_RC; see dist/t1/preflight.log"
fi

# Some preflight stages intentionally run deterministic generators before checking their
# outputs. T1 must prove those generators did not leave any delta behind.
DIRTY_AFTER="$(git status --porcelain=v1 --untracked-files=all)"
if [ -z "$DIRTY_AFTER" ]; then
  record_pass worktree_after clean
else
  printf '%s\n' "$DIRTY_AFTER" > "$OUT_DIR/dirty_worktree_after.txt"
  record_fail worktree_after "preflight left source drift; see dist/t1/dirty_worktree_after.txt"
fi

POST_COMMIT="$(git rev-parse HEAD)"
POST_TREE="$(git rev-parse 'HEAD^{tree}')"
if [ "$POST_COMMIT" = "$ACTUAL_COMMIT" ] && [ "$POST_TREE" = "$ACTUAL_TREE" ]; then
  record_pass identity_after_preflight unchanged
else
  record_fail identity_after_preflight "commit/tree changed during gate"
fi

python3 - "$OUT_DIR/t1_canonical_state.json" \
  "$EXPECTED_COMMIT" "$ACTUAL_COMMIT" "$EXPECTED_TREE" "$ACTUAL_TREE" "$ACTUAL_REF" \
  "$FAILS" "$PREFLIGHT_RC" <<'PY'
import datetime
import json
import pathlib
import sys

(out, expected_commit, actual_commit, expected_tree, actual_tree, ref,
 failures, preflight_rc) = sys.argv[1:]
payload = {
    "gate": "G-T1-A",
    "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
    "expected_commit": expected_commit,
    "actual_commit": actual_commit,
    "expected_tree": expected_tree,
    "actual_tree": actual_tree,
    "ref": ref,
    "failures": int(failures),
    "preflight_exit_code": int(preflight_rc),
    "result": "PASS" if int(failures) == 0 else "FAIL",
}
pathlib.Path(out).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
PY

if [ "$FAILS" -ne 0 ]; then
  echo "T1_CANONICAL_FAIL failures=$FAILS receipt=$OUT_DIR/t1_canonical_state.json" >&2
  exit 1
fi

echo "T1_CANONICAL_PASS commit=$ACTUAL_COMMIT tree=$ACTUAL_TREE receipt=$OUT_DIR/t1_canonical_state.json"
