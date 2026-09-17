#!/usr/bin/env bash
set -euo pipefail

ROOT="${SOS_REPO_ROOT:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
EVIDENCE="${1:?usage: package_p4_evidence.sh EVIDENCE_DIR OUTPUT_ZIP}"
OUTPUT="${2:?usage: package_p4_evidence.sh EVIDENCE_DIR OUTPUT_ZIP}"
EXPECTED_SHA="${SOS_EXPECTED_SOURCE_SHA:-}"
EXPECTED_TREE="${SOS_EXPECTED_ROOT_TREE:-}"
VERIFIER="${SOS_P4_VERIFIER:-$ROOT/tools/verify_p4_evidence.py}"

fail(){ echo "P4_PACKAGE_FAIL: $*" >&2; exit 2; }
[[ "$EXPECTED_SHA" =~ ^[0-9a-f]{40}$ ]] || fail "SOS_EXPECTED_SOURCE_SHA full 40-char lowercase SHA is required; historical defaults are forbidden"
[[ "$EXPECTED_TREE" =~ ^[0-9a-f]{40}$ ]] || fail "SOS_EXPECTED_ROOT_TREE full 40-char lowercase tree SHA is required; historical defaults are forbidden"

EVIDENCE="$(python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$EVIDENCE")"
OUTPUT="$(python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$OUTPUT")"
[ -d "$EVIDENCE" ] || fail "evidence dir missing: $EVIDENCE"
[ -f "$VERIFIER" ] || fail "verifier missing: $VERIFIER"
case "$OUTPUT" in "$EVIDENCE"/*) fail "output ZIP must be outside evidence dir";; esac
mkdir -p "$(dirname "$OUTPUT")"
rm -f "$OUTPUT" "$OUTPUT.sha256"

# Same-executor precheck proves the evidence contract but is deliberately not
# promotion eligible. Independent eligibility is granted only after the provider
# archive is retrieved and re-verified through tools/verify_p4_evidence_zip.py.
python3 "$VERIFIER" "$EVIDENCE" --repo "$ROOT" \
  --expected-source-sha "$EXPECTED_SHA" --expected-root-tree "$EXPECTED_TREE" \
  --receipt "$EVIDENCE/P4_PROVIDER_PRECHECK_RECEIPT.json"

python3 - "$EVIDENCE" "$OUTPUT" <<'PY'
import sys
import zipfile
from pathlib import Path

root = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2]).resolve()
files = sorted(p for p in root.iterdir() if p.is_file() and p.stat().st_size > 0)
if not files:
    raise SystemExit("P4_PACKAGE_FAIL: evidence directory has no nonempty files")
with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
    for path in files:
        info = zipfile.ZipInfo(f"evidence/{path.name}", date_time=(1980, 1, 1, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o100644 << 16
        info.create_system = 3
        zf.writestr(info, path.read_bytes())
with zipfile.ZipFile(out, "r") as zf:
    bad = zf.testzip()
    if bad:
        raise SystemExit(f"P4_PACKAGE_FAIL: ZIP CRC failure: {bad}")
print(f"P4_PACKAGE_CONTENT_PASS files={len(files)}")
PY

test -s "$OUTPUT"
python3 - "$OUTPUT" <<'PY' > "$OUTPUT.sha256"
import hashlib, sys
from pathlib import Path
p=Path(sys.argv[1]); h=hashlib.sha256()
with p.open('rb') as f:
    for c in iter(lambda:f.read(1024*1024), b''): h.update(c)
print(f"{h.hexdigest()}  {p.name}")
PY
test -s "$OUTPUT.sha256"
echo "P4_EVIDENCE_PACKAGE_PASS zip=$OUTPUT sha256_file=$OUTPUT.sha256 promotion_claimed=0 source_sha=$EXPECTED_SHA root_tree=$EXPECTED_TREE"
