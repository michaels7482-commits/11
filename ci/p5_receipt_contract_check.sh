#!/usr/bin/env bash
set -euo pipefail

PYTHON_BIN="${PYTHON_BIN:-python3}"
if ! "$PYTHON_BIN" --version >/dev/null 2>&1; then PYTHON_BIN=python; fi
"$PYTHON_BIN" --version >/dev/null 2>&1 || { echo "P5_RECEIPT_CONTRACT_FAIL: usable Python runtime required" >&2; exit 5; }

RECEIPT="${1:-}"
MODE="${2:-final}"
[ -n "$RECEIPT" ] || { echo "P5_RECEIPT_CONTRACT_FAIL: receipt path required" >&2; exit 2; }
[ -s "$RECEIPT" ] || { echo "P5_RECEIPT_CONTRACT_FAIL: receipt missing/empty" >&2; exit 3; }
case "$MODE" in
  final|--runtime-only) ;;
  *) echo "P5_RECEIPT_CONTRACT_FAIL: unsupported mode: $MODE" >&2; exit 4 ;;
esac

"$PYTHON_BIN" - "$RECEIPT" "$MODE" <<'PY'
import datetime as dt, hashlib, json, re, sys
from pathlib import Path

p=Path(sys.argv[1]).resolve()
mode=sys.argv[2]
out=p.parent
with p.open(encoding='utf-8') as f:
    r=json.load(f)
if r.get('schemaVersion') != 1:
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: schemaVersion != 1')
if r.get('kind') != 'SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT':
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: unexpected receipt kind')
if r.get('result') != 'PASS':
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: result != PASS')
if r.get('p5Pass') is not True:
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: p5Pass != true')
started_utc=r.get('startedUtc')
generated_utc=r.get('generatedUtc')
try:
    started=dt.datetime.fromisoformat(str(started_utc).replace('Z','+00:00')).astimezone(dt.timezone.utc)
    generated=dt.datetime.fromisoformat(str(generated_utc).replace('Z','+00:00')).astimezone(dt.timezone.utc)
except Exception as exc:
    raise SystemExit(f'P5_RECEIPT_CONTRACT_FAIL: invalid run timestamps: {exc}')
if generated < started or generated - started > dt.timedelta(hours=6):
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: invalid runtime window')
EXPECTED_SOURCE_SHA='af6f71cc14e8721022f0e1aa442d11b9b4d52223'
EXPECTED_APK_SHA256='c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734'

def sha256(path: Path) -> str:
    digest=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''):
            digest.update(chunk)
    return digest.hexdigest()

source=r.get('sourceSha')
if not isinstance(source,str) or re.fullmatch(r'[0-9a-f]{40}', source) is None:
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: sourceSha binding missing/invalid')
if source != EXPECTED_SOURCE_SHA:
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: sourceSha is not the frozen canonical RC')
h=r.get('apkSha256')
p4h=r.get('p4ApkSha256')
installed=r.get('installedApkSha256')
for label,value in (('apkSha256',h),('p4ApkSha256',p4h),('installedApkSha256',installed)):
    if not isinstance(value,str) or re.fullmatch(r'[0-9a-f]{64}', value) is None:
        raise SystemExit(f'P5_RECEIPT_CONTRACT_FAIL: {label} binding missing/invalid')
if not (h == p4h == installed):
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: promoted/P4/installed APK hashes are not identical')
if h != EXPECTED_APK_SHA256:
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: APK SHA256 is not the exact promoted canonical APK')
if r.get('deviceClass') != 'EMULATOR':
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: deviceClass != EMULATOR')
if r.get('roKernelQemu') != '1':
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: roKernelQemu != 1')
if r.get('androidSdk') != 35:
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: androidSdk != 35')
if r.get('fontScaleObserved') != 2.0:
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: fontScaleObserved != 2.0')
night_mode=r.get('nightModeObserved')
if not isinstance(night_mode,str) or re.fullmatch(r'Night mode:\s*yes', night_mode, flags=re.IGNORECASE) is None:
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: nightModeObserved != yes')
if r.get('p6Eligible') is not True:
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: p6Eligible != true')
checks=r.get('checks') or {}
required={
    'installLaunch':'PASS',
    'installedExactApk':'PASS',
    'privateTargetPersistence':'PASS',
    'redInAppTarget':'PASS',
    'permissionDeniedSafeFallback':'PASS',
    'permissionDeniedFallbackActivity':'PASS',
    'permissionDeniedFallbackExactTargetMessage':'PASS',
    'accessibilityLargeDark':'PASS',
    'unexpectedSensitivePermissions':'ABSENT',
    'fatalCrash':'ABSENT',
    'anr':'ABSENT',
}
for key,value in required.items():
    if checks.get(key) != value:
        raise SystemExit(f'P5_RECEIPT_CONTRACT_FAIL: checks.{key} != {value}')
if checks.get('realSmsSent') is not False:
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: P5 must not claim a real SMS send')

if mode == '--runtime-only':
    print(f'P5_RUNTIME_RECEIPT_CONTRACT_PASS source_sha={source} apk_sha256={h} installed_exact=PASS visual_review=PENDING')
    raise SystemExit(0)

# Visual acceptance is deliberately external to text-only automation but remains
# cryptographically bound to the exact P5 evidence directory. The canonical
# harness still remains the sole P5 receipt authority; this validator only
# accepts that receipt when a review sidecar proves the captured 200%/dark UI.
review_path=out/'P5_VISUAL_REVIEW.json'
if not review_path.is_file() or review_path.stat().st_size == 0:
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: P5_VISUAL_REVIEW.json missing; visual acceptance pending')
try:
    review=json.loads(review_path.read_text(encoding='utf-8'))
except Exception as exc:
    raise SystemExit(f'P5_RECEIPT_CONTRACT_FAIL: invalid visual review JSON: {exc}')
if review.get('schemaVersion') != 1 or review.get('kind') != 'SOS_P5_VISUAL_REVIEW':
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: unexpected visual review schema/kind')
if review.get('result') != 'PASS':
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: visual review result != PASS')
if review.get('sourceSha') != source or review.get('apkSha256') != h:
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: visual review source/APK binding mismatch')
if review.get('startedUtc') != started_utc:
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: visual review run-start binding mismatch')
receipt_sha=sha256(p)
if review.get('p5ReceiptSha256') != receipt_sha:
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: visual review receipt hash mismatch')
criteria=review.get('criteria')
if not isinstance(criteria,dict):
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: visual review criteria missing')
for key in (
    'noTextClipping','noTextOverlap','noHiddenPrimaryActions',
    'trafficLightButtonsVisible','rtlHebrewReadable','darkModeUsable',
    'fallbackComposerReadable',
):
    if criteria.get(key) is not True:
        raise SystemExit(f'P5_RECEIPT_CONTRACT_FAIL: visual criterion not PASS: {key}')
review_evidence=review.get('visualEvidence')
if not isinstance(review_evidence,dict):
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: visualEvidence map missing')

for name in ('p5-final.png','p5-final.xml','p5-fallback.png','p5-fallback.xml','P5_VISUAL_STATE.txt'):
    evidence=out/name
    if not evidence.is_file() or evidence.stat().st_size == 0:
        raise SystemExit(f'P5_RECEIPT_CONTRACT_FAIL: visual evidence missing/empty: {name}')
    actual=sha256(evidence)
    expected=review_evidence.get(name)
    if not isinstance(expected,str) or re.fullmatch(r'[0-9a-f]{64}', expected) is None:
        raise SystemExit(f'P5_RECEIPT_CONTRACT_FAIL: visual review hash missing/invalid: {name}')
    if actual != expected:
        raise SystemExit(f'P5_RECEIPT_CONTRACT_FAIL: visual evidence hash mismatch: {name}')

review_sha=sha256(review_path)
print(f'P5_RECEIPT_CONTRACT_PASS source_sha={source} apk_sha256={h} installed_exact=PASS visual_review_sha256={review_sha}')
PY
