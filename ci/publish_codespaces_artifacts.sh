#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

SOURCE_SHA="$(git rev-parse HEAD)"
SHORT_SHA="${SOURCE_SHA:0:12}"
DIST="${SOS_DIST_DIR:-$ROOT/dist/codespace}"
ARTIFACT_BRANCH="artifacts/sos-codespaces-$SOURCE_SHA"

STATUS="$DIST/status.txt"
SOURCE_FILE="$DIST/SOURCE_COMMIT.txt"
SHA_FILE="$DIST/SHA256SUMS.txt"
VERIFY_JSON="$DIST/ARTIFACT_VERIFICATION.json"
BADGING="$DIST/APK_BADGING.txt"
APK_SIGNATURE="$DIST/APK_SIGNATURE.txt"
METADATA="$DIST/ARTIFACT_METADATA.txt"
NATIVE_GATE="$DIST/NATIVE_LIBS_16KB_GATE.txt"
ZIPALIGN_EVIDENCE="$DIST/ZIPALIGN_16KB.txt"
REPRO_EVIDENCE="$DIST/REPRODUCIBILITY.txt"
BUILD_LOG="$DIST/build.log"
APK="$DIST/LO_MEHAKIM_SOS_TEST_${SHORT_SHA}.apk"
AAB="$DIST/LO_MEHAKIM_SOS_UNSIGNED_TEST_${SHORT_SHA}.aab"

for required in \
  "$STATUS" \
  "$SOURCE_FILE" \
  "$SHA_FILE" \
  "$VERIFY_JSON" \
  "$BADGING" \
  "$APK_SIGNATURE" \
  "$METADATA" \
  "$NATIVE_GATE" \
  "$ZIPALIGN_EVIDENCE" \
  "$REPRO_EVIDENCE" \
  "$BUILD_LOG"; do
  test -s "$required" || { echo "ARTIFACT_PUBLISH_FAIL: missing required evidence $(basename "$required")" >&2; exit 91; }
done

grep -Fxq "result=PASS" "$STATUS" || { echo "ARTIFACT_PUBLISH_FAIL: build did not PASS" >&2; exit 94; }
grep -Fxq "reproducibility_requested=1" "$STATUS" || { echo "ARTIFACT_PUBLISH_FAIL: Codespaces artifact must come from reproducibility mode" >&2; exit 98; }
grep -Fxq "REPRODUCIBILITY_PASS=1" "$REPRO_EVIDENCE" || { echo "ARTIFACT_PUBLISH_FAIL: reproducibility evidence is not PASS" >&2; exit 99; }
[ "$(tr -d '\r\n' < "$SOURCE_FILE")" = "$SOURCE_SHA" ] || {
  echo "ARTIFACT_PUBLISH_FAIL: evidence SHA is not current source HEAD" >&2
  exit 95
}

test -s "$APK" || { echo "ARTIFACT_PUBLISH_FAIL: canonical candidate APK missing: $(basename "$APK")" >&2; exit 96; }
test -s "$AAB" || { echo "ARTIFACT_PUBLISH_FAIL: canonical candidate AAB missing: $(basename "$AAB")" >&2; exit 97; }

python3 - "$VERIFY_JSON" "$APK" "$AAB" "$SHA_FILE" <<'PY'
import hashlib
import json
import sys
from pathlib import Path

verify_path = Path(sys.argv[1])
apk = Path(sys.argv[2])
aab = Path(sys.argv[3])
sha_file = Path(sys.argv[4])

with verify_path.open("r", encoding="utf-8") as fh:
    data = json.load(fh)

expected = {
    "schemaVersion": 3,
    "result": "PASS",
    "buildToolsVersion": "36.0.0",
    "zipalign16k": "PASS",
    "aabSignatureState": "UNSIGNED_VERIFIED",
    "playUploadReady": False,
}
for key, value in expected.items():
    if data.get(key) != value:
        raise SystemExit(f"ARTIFACT_PUBLISH_FAIL: verification field {key}={data.get(key)!r}, expected {value!r}")

def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

apk_sha = digest(apk)
aab_sha = digest(aab)
if data.get("apk", {}).get("sha256") != apk_sha:
    raise SystemExit("ARTIFACT_PUBLISH_FAIL: APK bytes do not match ARTIFACT_VERIFICATION.json")
if data.get("aab", {}).get("sha256") != aab_sha:
    raise SystemExit("ARTIFACT_PUBLISH_FAIL: AAB bytes do not match ARTIFACT_VERIFICATION.json")

listed = set()
for raw in sha_file.read_text(encoding="utf-8").splitlines():
    raw = raw.strip()
    if not raw:
        continue
    listed.add(raw.split()[0])
if apk_sha not in listed or aab_sha not in listed:
    raise SystemExit("ARTIFACT_PUBLISH_FAIL: SHA256SUMS.txt does not bind both published artifacts")

print("ARTIFACT_PUBLISH_PRECHECK_PASS schema=3 build_tools=36.0.0 zipalign16k=PASS aab_signature=UNSIGNED_VERIFIED reproducible=PASS canonical_outputs=PASS build_log=REQUIRED")
PY

# Immutable-per-SHA publication must also be idempotent. A second successful worker
# for the same exact SHA must never overwrite the first artifact branch, but it also
# must not fail merely because identical verified evidence already exists. Verify the
# remote branch against the current reproducible local bytes and the complete required
# evidence set, then re-validate the content of the critical evidence files.
REMOTE_TRACKING_REF="refs/remotes/origin/$ARTIFACT_BRANCH"
if git ls-remote --exit-code --heads origin "refs/heads/$ARTIFACT_BRANCH" >/dev/null 2>&1; then
  git fetch --no-tags origin "refs/heads/$ARTIFACT_BRANCH:$REMOTE_TRACKING_REF" >/dev/null

  REMOTE_REQUIRED_FILES=(
    "SOURCE_COMMIT.txt"
    "BUILD_STATUS.txt"
    "ARTIFACT_VERIFICATION.json"
    "APK_BADGING.txt"
    "APK_SIGNATURE.txt"
    "ARTIFACT_METADATA.txt"
    "NATIVE_LIBS_16KB_GATE.txt"
    "ZIPALIGN_16KB.txt"
    "REPRODUCIBILITY.txt"
    "BUILD_LOG.txt"
    "SHA256SUMS.txt"
    "ARTIFACT_MANIFEST.txt"
    "SOS_CURRENT_TEST.apk"
    "SOS_CURRENT_UNSIGNED_VERIFIED_TEST.aab"
  )
  for remote_required in "${REMOTE_REQUIRED_FILES[@]}"; do
    REMOTE_SIZE="$(git cat-file -s "$REMOTE_TRACKING_REF:$remote_required" 2>/dev/null || true)"
    if ! [[ "$REMOTE_SIZE" =~ ^[1-9][0-9]*$ ]]; then
      echo "ARTIFACT_PUBLISH_COLLISION_FAIL: existing immutable branch is missing required nonempty evidence: $remote_required" >&2
      exit 100
    fi
  done

  REMOTE_SOURCE="$(git show "$REMOTE_TRACKING_REF:SOURCE_COMMIT.txt" 2>/dev/null | tr -d '\r\n' || true)"
  REMOTE_STATUS="$(git show "$REMOTE_TRACKING_REF:BUILD_STATUS.txt" 2>/dev/null || true)"
  REMOTE_REPRO="$(git show "$REMOTE_TRACKING_REF:REPRODUCIBILITY.txt" 2>/dev/null || true)"
  REMOTE_MANIFEST="$(git show "$REMOTE_TRACKING_REF:ARTIFACT_MANIFEST.txt" 2>/dev/null || true)"

  LOCAL_APK_SHA="$(python3 - "$APK" <<'PY'
import hashlib, sys
h = hashlib.sha256()
with open(sys.argv[1], "rb") as fh:
    for chunk in iter(lambda: fh.read(1024*1024), b""):
        h.update(chunk)
print(h.hexdigest())
PY
)"
  LOCAL_AAB_SHA="$(python3 - "$AAB" <<'PY'
import hashlib, sys
h = hashlib.sha256()
with open(sys.argv[1], "rb") as fh:
    for chunk in iter(lambda: fh.read(1024*1024), b""):
        h.update(chunk)
print(h.hexdigest())
PY
)"
  REMOTE_APK_SHA="$(git show "$REMOTE_TRACKING_REF:SOS_CURRENT_TEST.apk" 2>/dev/null | python3 -c 'import hashlib,sys; h=hashlib.sha256(); [h.update(c) for c in iter(lambda: sys.stdin.buffer.read(1024*1024), b"")]; print(h.hexdigest())' || true)"
  REMOTE_AAB_SHA="$(git show "$REMOTE_TRACKING_REF:SOS_CURRENT_UNSIGNED_VERIFIED_TEST.aab" 2>/dev/null | python3 -c 'import hashlib,sys; h=hashlib.sha256(); [h.update(c) for c in iter(lambda: sys.stdin.buffer.read(1024*1024), b"")]; print(h.hexdigest())' || true)"

  REMOTE_EVIDENCE_TMP="$(mktemp -d)"
  git show "$REMOTE_TRACKING_REF:ARTIFACT_VERIFICATION.json" > "$REMOTE_EVIDENCE_TMP/ARTIFACT_VERIFICATION.json"
  git show "$REMOTE_TRACKING_REF:SHA256SUMS.txt" > "$REMOTE_EVIDENCE_TMP/SHA256SUMS.txt"
  git show "$REMOTE_TRACKING_REF:BUILD_LOG.txt" > "$REMOTE_EVIDENCE_TMP/BUILD_LOG.txt"
  if ! python3 - \
      "$REMOTE_EVIDENCE_TMP/ARTIFACT_VERIFICATION.json" \
      "$REMOTE_EVIDENCE_TMP/SHA256SUMS.txt" \
      "$REMOTE_EVIDENCE_TMP/BUILD_LOG.txt" \
      "$SOURCE_SHA" "$REMOTE_APK_SHA" "$REMOTE_AAB_SHA" <<'PY'
import json
import sys
from pathlib import Path

verify_path = Path(sys.argv[1])
sha_path = Path(sys.argv[2])
log_path = Path(sys.argv[3])
source_sha = sys.argv[4]
apk_sha = sys.argv[5]
aab_sha = sys.argv[6]

with verify_path.open("r", encoding="utf-8") as fh:
    data = json.load(fh)

expected = {
    "schemaVersion": 3,
    "result": "PASS",
    "buildToolsVersion": "36.0.0",
    "zipalign16k": "PASS",
    "aabSignatureState": "UNSIGNED_VERIFIED",
    "playUploadReady": False,
}
for key, value in expected.items():
    if data.get(key) != value:
        raise SystemExit(f"REMOTE_EVIDENCE_FAIL: {key}={data.get(key)!r}, expected {value!r}")
if data.get("apk", {}).get("sha256") != apk_sha:
    raise SystemExit("REMOTE_EVIDENCE_FAIL: verification JSON APK hash does not match remote APK bytes")
if data.get("aab", {}).get("sha256") != aab_sha:
    raise SystemExit("REMOTE_EVIDENCE_FAIL: verification JSON AAB hash does not match remote AAB bytes")

sums = {}
for raw in sha_path.read_text(encoding="utf-8").splitlines():
    raw = raw.strip()
    if not raw:
        continue
    parts = raw.split(maxsplit=1)
    if len(parts) != 2:
        raise SystemExit("REMOTE_EVIDENCE_FAIL: malformed SHA256SUMS.txt")
    sums[parts[1].lstrip("* ")] = parts[0]
if sums.get("SOS_CURRENT_TEST.apk") != apk_sha:
    raise SystemExit("REMOTE_EVIDENCE_FAIL: SHA256SUMS.txt does not bind remote APK")
if sums.get("SOS_CURRENT_UNSIGNED_VERIFIED_TEST.aab") != aab_sha:
    raise SystemExit("REMOTE_EVIDENCE_FAIL: SHA256SUMS.txt does not bind remote AAB")

pass_line = f"SOS_ANDROID_BUILD_PASS source_sha={source_sha}"
if pass_line not in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
    raise SystemExit("REMOTE_EVIDENCE_FAIL: BUILD_LOG.txt lacks exact source PASS marker")

print("REMOTE_EVIDENCE_CONTENT_PASS schema=3 hashes=BOUND build_log_source=PASS")
PY
  then
    rm -rf "$REMOTE_EVIDENCE_TMP"
    echo "ARTIFACT_PUBLISH_COLLISION_FAIL: existing immutable branch contains inconsistent evidence" >&2
    exit 100
  fi
  rm -rf "$REMOTE_EVIDENCE_TMP"

  if [ "$REMOTE_SOURCE" = "$SOURCE_SHA" ] \
    && grep -Fxq "result=PASS" <<<"$REMOTE_STATUS" \
    && grep -Fxq "source_sha=$SOURCE_SHA" <<<"$REMOTE_STATUS" \
    && grep -Fxq "reproducibility_requested=1" <<<"$REMOTE_STATUS" \
    && grep -Fxq "REPRODUCIBILITY_PASS=1" <<<"$REMOTE_REPRO" \
    && grep -Fxq "source_sha=$SOURCE_SHA" <<<"$REMOTE_MANIFEST" \
    && grep -Fxq "immutable_per_sha=1" <<<"$REMOTE_MANIFEST" \
    && grep -Fxq "canonical_outputs=1" <<<"$REMOTE_MANIFEST" \
    && grep -Fxq "reproducibility=PASS" <<<"$REMOTE_MANIFEST" \
    && grep -Fxq "build_log=BUILD_LOG.txt" <<<"$REMOTE_MANIFEST" \
    && [ "$REMOTE_APK_SHA" = "$LOCAL_APK_SHA" ] \
    && [ "$REMOTE_AAB_SHA" = "$LOCAL_AAB_SHA" ]; then
    echo "CODESPACES_ARTIFACT_ALREADY_EXISTS_VERIFIED source_sha=$SOURCE_SHA branch=$ARTIFACT_BRANCH immutable_per_sha=1 idempotent=PASS evidence_complete=1 evidence_consistent=1"
    exit 0
  fi

  echo "ARTIFACT_PUBLISH_COLLISION_FAIL: immutable per-SHA branch already exists but does not match current verified evidence" >&2
  exit 100
fi

PUBLISH_DIR="$(mktemp -d)"
LOCAL_BRANCH="codespaces-artifacts-${SHORT_SHA}-$$"
cleanup() {
  set +e
  git worktree remove --force "$PUBLISH_DIR" >/dev/null 2>&1 || true
  git branch -D "$LOCAL_BRANCH" >/dev/null 2>&1 || true
  rm -rf "$PUBLISH_DIR"
}
trap cleanup EXIT

git worktree add --detach "$PUBLISH_DIR" "$SOURCE_SHA" >/dev/null
(
  cd "$PUBLISH_DIR"
  git switch --orphan "$LOCAL_BRANCH" >/dev/null
  git rm -rf . >/dev/null 2>&1 || true
  git clean -fdx >/dev/null 2>&1 || true

  cp "$APK" SOS_CURRENT_TEST.apk
  cp "$AAB" SOS_CURRENT_UNSIGNED_VERIFIED_TEST.aab
  cp "$SOURCE_FILE" SOURCE_COMMIT.txt
  cp "$STATUS" BUILD_STATUS.txt
  cp "$VERIFY_JSON" ARTIFACT_VERIFICATION.json
  cp "$BADGING" APK_BADGING.txt
  cp "$APK_SIGNATURE" APK_SIGNATURE.txt
  cp "$METADATA" ARTIFACT_METADATA.txt
  cp "$NATIVE_GATE" NATIVE_LIBS_16KB_GATE.txt
  cp "$ZIPALIGN_EVIDENCE" ZIPALIGN_16KB.txt
  cp "$REPRO_EVIDENCE" REPRODUCIBILITY.txt
  cp "$BUILD_LOG" BUILD_LOG.txt

  python3 - SOS_CURRENT_TEST.apk SOS_CURRENT_UNSIGNED_VERIFIED_TEST.aab <<'PY' > SHA256SUMS.txt
import hashlib
import sys
from pathlib import Path
for raw in sys.argv[1:]:
    path = Path(raw)
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    print(f"{h.hexdigest()}  {path.name}")
PY

  cat > BUILD_README.txt <<EOF
SOS Android candidate build evidence
source_sha=$SOURCE_SHA
artifact_branch=$ARTIFACT_BRANCH
artifact_verification_schema=3
build_tools_version=36.0.0
zipalign_16kb=PASS
aab_signature_state=UNSIGNED_VERIFIED
reproducibility=PASS
build_log=REQUIRED_PRESENT
aab_kind=UNSIGNED_STRUCTURAL_TEST
play_upload_ready=0
This is a reproducible, verified unsigned candidate-test artifact, not a Google Play upload candidate.
EOF

  cat > ARTIFACT_MANIFEST.txt <<EOF
artifact_branch=$ARTIFACT_BRANCH
source_sha=$SOURCE_SHA
source_short_sha=$SHORT_SHA
apk=SOS_CURRENT_TEST.apk
aab=SOS_CURRENT_UNSIGNED_VERIFIED_TEST.aab
build_log=BUILD_LOG.txt
kind=candidate-test-evidence
artifact_verification_schema=3
build_tools_version=36.0.0
zipalign_16kb=PASS
aab_signature_state=UNSIGNED_VERIFIED
reproducibility=PASS
play_upload_ready=0
immutable_per_sha=1
canonical_outputs=1
idempotent_publication=1
EOF

  git add -A
  git -c user.name="SOS Codespaces Builder" \
      -c user.email="sos-codespaces@users.noreply.github.com" \
      commit -m "artifact: SOS candidate ${SHORT_SHA}" >/dev/null

  # One immutable artifact branch per exact source SHA. No force-push is allowed:
  # a stale Codespace can never overwrite evidence from another source revision.
  git push origin "HEAD:refs/heads/$ARTIFACT_BRANCH"
)

echo "CODESPACES_ARTIFACT_PUBLISH_PASS source_sha=$SOURCE_SHA branch=$ARTIFACT_BRANCH evidence_schema=3 reproducible=1 immutable_per_sha=1 canonical_outputs=1 build_log=required idempotent=1"
