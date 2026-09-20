#!/usr/bin/env python3
"""Fail-closed acceptance contract for the additive Android 16/API 36 gate.

This gate never replaces P5 or P6.  It accepts only the frozen APK identity and
requires a cryptographic reference to a canonical P5 bundle that independently
passes the repository's P5 contract.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

SOURCE_SHA = "af6f71cc14e8721022f0e1aa442d11b9b4d52223"
APK_SHA256 = "c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"
HEX64 = re.compile(r"[0-9a-f]{64}")
REQUIRED_CHECKS = {
    "installLaunch": "PASS",
    "installedExactApk": "PASS",
    "launcherOnlyNavigation": "PASS",
    "predictiveBack": "PASS",
    "edgeToEdgeSafeAreas": "PASS",
    "gestureNavigation": "PASS",
    "threeButtonNavigation": "PASS",
    "largeFont200": "PASS",
    "darkMode": "PASS",
    "fatalCrash": "ABSENT",
    "anr": "ABSENT",
}


class ContractError(ValueError):
    pass


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_receipt(receipt: dict, p5_receipt_sha256: str) -> None:
    expected = {
        "schemaVersion": 1,
        "kind": "SOS_API36_SAME_APK_COMPATIBILITY_RECEIPT",
        "result": "PASS",
        "api36Pass": True,
        "sourceSha": SOURCE_SHA,
        "apkSha256": APK_SHA256,
        "p4ApkSha256": APK_SHA256,
        "installedApkSha256": APK_SHA256,
        "deviceClass": "EMULATOR",
        "roKernelQemu": "1",
        "androidSdk": 36,
        "targetSdk": 36,
        "p5Prerequisite": "PASS",
        "replacesCanonicalP5": False,
    }
    for key, value in expected.items():
        if receipt.get(key) != value:
            raise ContractError(f"{key} != {value!r}")

    bound = receipt.get("p5ReceiptSha256")
    if not isinstance(bound, str) or HEX64.fullmatch(bound) is None:
        raise ContractError("p5ReceiptSha256 missing/invalid")
    if bound != p5_receipt_sha256:
        raise ContractError("p5ReceiptSha256 does not bind the supplied P5 receipt")

    checks = receipt.get("checks")
    if not isinstance(checks, dict):
        raise ContractError("checks missing")
    for key, value in REQUIRED_CHECKS.items():
        if checks.get(key) != value:
            raise ContractError(f"checks.{key} != {value}")
    if checks.get("realSmsSent") is not False:
        raise ContractError("checks.realSmsSent != false")


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("API36_CONTRACT_FAIL: usage: api36_same_apk_contract_check.py RECEIPT P5_RECEIPT", file=sys.stderr)
        return 2
    receipt_path, p5_path = map(lambda item: Path(item).resolve(), argv[1:])
    for label, path in (("API36 receipt", receipt_path), ("P5 receipt", p5_path)):
        if not path.is_file() or path.stat().st_size == 0:
            print(f"API36_CONTRACT_FAIL: {label} missing/empty", file=sys.stderr)
            return 3

    root = Path(__file__).resolve().parents[1]
    p5_contract = root / "ci" / "p5_receipt_contract_check.sh"
    completed = subprocess.run(
        ["bash", str(p5_contract), str(p5_path)], text=True, capture_output=True
    )
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).strip()
        print(f"API36_CONTRACT_FAIL: canonical P5 prerequisite rejected: {detail}", file=sys.stderr)
        return 4

    try:
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        validate_receipt(receipt, sha256(p5_path))
    except (OSError, json.JSONDecodeError, ContractError) as exc:
        print(f"API36_CONTRACT_FAIL: {exc}", file=sys.stderr)
        return 5

    print(
        "API36_CONTRACT_PASS "
        f"source_sha={SOURCE_SHA} apk_sha256={APK_SHA256} "
        f"p5_receipt_sha256={sha256(p5_path)} sdk=36"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
