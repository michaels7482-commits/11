#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def parse_kv(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw in path.read_text(encoding='utf-8').splitlines():
        if not raw or raw.lstrip().startswith('#') or '=' not in raw:
            continue
        k, v = raw.split('=', 1)
        out[k.strip()] = v.strip()
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--p5-dir', required=True)
    ap.add_argument('--apk', required=True)
    ap.add_argument('--out', default=None)
    args = ap.parse_args()

    p5_dir = Path(args.p5_dir).resolve()
    apk = Path(args.apk).resolve()
    txt = p5_dir / 'P5_RECEIPT.txt'
    if not txt.is_file() or txt.stat().st_size == 0:
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: P5_RECEIPT.txt missing/empty')
    if not apk.is_file() or apk.stat().st_size == 0:
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: APK missing/empty')

    kv = parse_kv(txt)
    if kv.get('result') != 'PASS':
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: source receipt result != PASS')
    if kv.get('kind') != 'SOS_P5_EMULATOR_ACCEPTANCE':
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: unexpected P5 receipt kind')
    if kv.get('device_class') != 'EMULATOR':
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: P5 source receipt is not emulator acceptance')
    if kv.get('real_sms_sent') != '0':
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: P5 must not claim real SMS send')

    source_sha = kv.get('source_sha', '')
    if re.fullmatch(r'[0-9a-f]{40}', source_sha) is None:
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: invalid/missing source_sha')

    expected = kv.get('apk_sha256', '')
    actual = sha256(apk)
    if re.fullmatch(r'[0-9a-f]{64}', expected) is None:
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: invalid/missing apk_sha256')
    if actual != expected:
        raise SystemExit(f'P5_RECEIPT_NORMALIZE_FAIL: APK hash mismatch expected={expected} actual={actual}')

    installed_hash_file = p5_dir / 'INSTALLED_APK_SHA256.txt'
    if not installed_hash_file.is_file() or installed_hash_file.stat().st_size == 0:
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: installed APK hash evidence missing/empty')
    installed_hash = installed_hash_file.read_text(encoding='utf-8').strip()
    if re.fullmatch(r'[0-9a-f]{64}', installed_hash) is None:
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: installed APK hash evidence invalid')
    if installed_hash != actual:
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: installed APK does not equal promoted P4 APK')

    fallback_identity_file = p5_dir / 'P5_FALLBACK_IDENTITY.txt'
    if not fallback_identity_file.is_file() or fallback_identity_file.stat().st_size == 0:
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: exact fallback identity evidence missing/empty')
    fallback = parse_kv(fallback_identity_file)
    if fallback.get('canonical_target') != '+972501234567':
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: fallback target is not the canonical RED endpoint')
    if fallback.get('message') != 'צריך עזרה עכשיו. בבקשה צור/י איתי קשר מיד. קשה לי לדבר.':
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: fallback message is not the canonical RED message')
    if fallback.get('target_intent') != 'PASS' or fallback.get('message_prefill') != 'PASS':
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: exact fallback target/message proof missing')
    if fallback.get('real_sms_sent') != '0':
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: fallback evidence must prove no real SMS was sent')

    required_pass = [
        'install_launch',
        'private_target_persistence',
        'red_in_app_target',
        'permission_denied_safe_fallback',
        'permission_denied_fallback_activity',
        'accessibility_large_dark',
    ]
    for key in required_pass:
        if kv.get(key) != 'PASS':
            raise SystemExit(f'P5_RECEIPT_NORMALIZE_FAIL: {key} != PASS')
    if kv.get('unexpected_sensitive_permissions') != 'ABSENT':
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: unexpected sensitive permissions not ABSENT')
    if kv.get('fatal_crash') != 'ABSENT':
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: fatal crash not ABSENT')

    p4_receipt = p5_dir / kv.get('p4_receipt', 'P4_INDEPENDENT_RECEIPT.json')
    if not p4_receipt.is_file() or p4_receipt.stat().st_size == 0:
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: copied P4 receipt missing/empty')
    try:
        p4 = json.loads(p4_receipt.read_text(encoding='utf-8'))
    except Exception as exc:
        raise SystemExit(f'P5_RECEIPT_NORMALIZE_FAIL: invalid P4 receipt: {exc}') from exc
    if p4.get('result') != 'PASS' or p4.get('kind') != 'SOS_P4_INDEPENDENT_EVIDENCE_RECEIPT':
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: copied P4 receipt is not independent PASS')
    if p4.get('promotionEligible') is not True or p4.get('independentRetrievalVerified') is not True:
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: copied P4 receipt is not promotion eligible')
    if p4.get('sourceSha') != source_sha:
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: P5 source_sha != P4 sourceSha')
    p4_apk = p4.get('apk') or {}
    if p4_apk.get('sha256') != actual:
        raise SystemExit('P5_RECEIPT_NORMALIZE_FAIL: APK bytes do not match independent P4 receipt')
    p4_sha = sha256(p4_receipt)

    receipt = {
        'schemaVersion': 1,
        'kind': 'SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT',
        'result': 'PASS',
        'p5Pass': True,
        'sourceSha': source_sha,
        'apkFile': apk.name,
        'apkSha256': actual,
        'p4ApkSha256': actual,
        'installedApkSha256': installed_hash,
        'p4ReceiptFile': p4_receipt.name,
        'p4ReceiptSha256': p4_sha,
        'deviceClass': 'EMULATOR',
        'checks': {
            'installLaunch': 'PASS',
            'installedExactApk': 'PASS',
            'privateTargetPersistence': 'PASS',
            'redInAppTarget': 'PASS',
            'permissionDeniedSafeFallback': 'PASS',
            'permissionDeniedFallbackActivity': 'PASS',
            'permissionDeniedFallbackExactTargetMessage': 'PASS',
            'accessibilityLargeDark': 'PASS',
            'unexpectedSensitivePermissions': 'ABSENT',
            'fatalCrash': 'ABSENT',
            'realSmsSent': False,
        },
        'p6Eligible': True,
        'p6StillRequires': ['PHYSICAL_ANDROID', 'SIM_READY', 'CARRIER_SMS_ACCEPTANCE'],
    }

    out = Path(args.out).resolve() if args.out else p5_dir / 'P5_RECEIPT.json'
    out.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'P5_RECEIPT_NORMALIZE_PASS source_sha={source_sha} out={out} apk_sha256={actual}')


if __name__ == '__main__':
    main()
