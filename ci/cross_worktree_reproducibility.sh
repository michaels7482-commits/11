#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"
DIST="${1:-$ROOT/dist/ci}"
SOURCE_SHA="$(tr -d '\r\n' < "$DIST/SOURCE_COMMIT.txt")"
SHORT_SHA="${SOURCE_SHA:0:12}"
PRIMARY_APK="$DIST/LO_MEHAKIM_SOS_TEST_${SHORT_SHA}.apk"
PRIMARY_AAB="$DIST/LO_MEHAKIM_SOS_UNSIGNED_TEST_${SHORT_SHA}.aab"
EXPECTED_REF="${SOS_EXPECTED_SOURCE_REF:-${GITHUB_REF_NAME:-$(git symbolic-ref --quiet --short HEAD 2>/dev/null || true)}}"

fail(){ echo "CROSS_WORKTREE_REPRO_FAIL: $*" >&2; exit 2; }
[ -s "$PRIMARY_APK" ] || fail "primary APK missing"
[ -s "$PRIMARY_AAB" ] || fail "primary AAB missing"
[[ "$SOURCE_SHA" =~ ^[0-9a-f]{40}$ ]] || fail "SOURCE_COMMIT.txt is not a full SHA"
git cat-file -e "${SOURCE_SHA}^{commit}" 2>/dev/null || fail "source commit unavailable"

TMP_BASE="${RUNNER_TEMP:-/tmp}"
ALT_ROOT="$(mktemp -d "$TMP_BASE/sos-repro-${SHORT_SHA}-XXXXXXXX")"
ALT_DIST="$ALT_ROOT-evidence"
cleanup(){
  set +e
  git worktree remove --force "$ALT_ROOT" >/dev/null 2>&1 || true
  rm -rf "$ALT_ROOT" "$ALT_DIST"
}
trap cleanup EXIT
rm -rf "$ALT_ROOT"
git worktree add --detach "$ALT_ROOT" "$SOURCE_SHA" >/dev/null

# Prove the second build sees a genuinely different absolute source path while the exact
# Git commit/tree bytes remain identical. It reuses the canonical build entrypoint with
# its internal same-worktree loop disabled to avoid recursion.
[ "$(cd "$ALT_ROOT" && pwd -P)" != "$(pwd -P)" ] || fail "alternate worktree path is not distinct"
[ "$(git -C "$ALT_ROOT" rev-parse HEAD)" = "$SOURCE_SHA" ] || fail "alternate worktree SHA mismatch"
[ "$(git -C "$ALT_ROOT" rev-parse 'HEAD^{tree}')" = "$(git rev-parse 'HEAD^{tree}')" ] || fail "alternate root tree mismatch"
[ -z "$(git -C "$ALT_ROOT" status --porcelain=v1 --untracked-files=all)" ] || fail "alternate worktree not clean"

(
  cd "$ALT_ROOT"
  export SOS_VERIFY_REPRODUCIBLE=0
  export SOS_DIST_DIR="$ALT_DIST"
  export SOS_EXPECTED_SOURCE_SHA="$SOURCE_SHA"
  if [ -n "$EXPECTED_REF" ]; then export SOS_EXPECTED_SOURCE_REF="$EXPECTED_REF"; fi
  bash ci/android_candidate_build.sh
)

ALT_APK="$ALT_DIST/LO_MEHAKIM_SOS_TEST_${SHORT_SHA}.apk"
ALT_AAB="$ALT_DIST/LO_MEHAKIM_SOS_UNSIGNED_TEST_${SHORT_SHA}.aab"
[ -s "$ALT_APK" ] || fail "alternate APK missing"
[ -s "$ALT_AAB" ] || fail "alternate AAB missing"

sha256(){ python3 - "$1" <<'PY'
import hashlib,sys
h=hashlib.sha256()
with open(sys.argv[1],'rb') as f:
    for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
print(h.hexdigest())
PY
}
P_APK="$(sha256 "$PRIMARY_APK")"; A_APK="$(sha256 "$ALT_APK")"
P_AAB="$(sha256 "$PRIMARY_AAB")"; A_AAB="$(sha256 "$ALT_AAB")"
[ "$P_APK" = "$A_APK" ] || fail "APK differs across absolute source paths"
[ "$P_AAB" = "$A_AAB" ] || fail "AAB differs across absolute source paths"

cat >> "$DIST/REPRODUCIBILITY.txt" <<EOF
cross_worktree_primary_path=$(pwd -P)
cross_worktree_secondary_path=$ALT_ROOT
cross_worktree_apk_sha256=$P_APK
cross_worktree_aab_sha256=$P_AAB
CROSS_WORKTREE_REPRODUCIBILITY_PASS=1
EOF

echo "CROSS_WORKTREE_REPRO_PASS source_sha=$SOURCE_SHA apk=$P_APK aab=$P_AAB"
