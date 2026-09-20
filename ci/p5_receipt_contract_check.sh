#!/usr/bin/env bash
set -euo pipefail

RECEIPT="${1:-}"
[ -n "$RECEIPT" ] || { echo "P5_RECEIPT_CONTRACT_FAIL: receipt path required" >&2; exit 2; }
[ -s "$RECEIPT" ] || { echo "P5_RECEIPT_CONTRACT_FAIL: receipt missing/empty" >&2; exit 3; }

python3 - "$RECEIPT" <<'PY'
import json, re, sys
p=sys.argv[1]
with open(p, encoding='utf-8') as f:
    r=json.load(f)
if r.get('schemaVersion') != 1:
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: schemaVersion != 1')
if r.get('kind') != 'SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT':
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: unexpected receipt kind')
if r.get('result') != 'PASS':
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: result != PASS')
if r.get('p5Pass') is not True:
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: p5Pass != true')
source=r.get('sourceSha')
if not isinstance(source,str) or re.fullmatch(r'[0-9a-f]{40}', source) is None:
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: sourceSha binding missing/invalid')
h=r.get('apkSha256')
p4h=r.get('p4ApkSha256')
installed=r.get('installedApkSha256')
for label,value in (('apkSha256',h),('p4ApkSha256',p4h),('installedApkSha256',installed)):
    if not isinstance(value,str) or re.fullmatch(r'[0-9a-f]{64}', value) is None:
        raise SystemExit(f'P5_RECEIPT_CONTRACT_FAIL: {label} binding missing/invalid')
if not (h == p4h == installed):
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: promoted/P4/installed APK hashes are not identical')
if r.get('deviceClass') != 'EMULATOR':
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: deviceClass != EMULATOR')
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
    'visualReviewBound':'PASS',
    'unexpectedSensitivePermissions':'ABSENT',
    'fatalCrash':'ABSENT',
}
for key,value in required.items():
    if checks.get(key) != value:
        raise SystemExit(f'P5_RECEIPT_CONTRACT_FAIL: checks.{key} != {value}')
if checks.get('realSmsSent') is not False:
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: P5 must not claim a real SMS send')
visual=r.get('visualEvidence')
if not isinstance(visual, dict):
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: visualEvidence missing')
for name in ('p5-final.png','p5-final.xml','p5-fallback.png','p5-fallback.xml'):
    digest=visual.get(name)
    if not isinstance(digest,str) or re.fullmatch(r'[0-9a-f]{64}',digest) is None:
        raise SystemExit(f'P5_RECEIPT_CONTRACT_FAIL: visualEvidence.{name} hash missing/invalid')
review_sha=r.get('visualReviewSha256')
if not isinstance(review_sha,str) or re.fullmatch(r'[0-9a-f]{64}',review_sha) is None:
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: visualReviewSha256 missing/invalid')
print(f'P5_RECEIPT_CONTRACT_PASS source_sha={source} apk_sha256={h} installed_exact=PASS visual_review=BOUND')
PY
