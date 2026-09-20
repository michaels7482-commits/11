#!/usr/bin/env python3
"""Fail-closed acceptance contract for additive Android 16/API 36 same-APK evidence."""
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
VISUAL_FILES = (
    "api36-gesture-home.png","api36-gesture-home.xml",
    "api36-threebutton-home.png","api36-threebutton-home.xml",
    "api36-large-dark.png","api36-large-dark.xml",
    "api36-predictive-back.mp4","API36_NAV_STATE.txt","API36_DEVICE.txt",
)
VISUAL_CRITERIA = (
    "predictiveBackTransitionUsable","edgeToEdgeGesturalSafe",
    "edgeToEdgeThreeButtonSafe","largeFont200Readable","darkModeUsable",
    "noTextClipping","noTextOverlap","noHiddenPrimaryActions","rtlHebrewReadable",
)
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
    digest=hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024*1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ContractError(f"invalid JSON {path.name}: {exc}") from exc

def validate_receipt(receipt: dict, p5_receipt_sha256: str, runtime_sha256: str, visual_review_sha256: str) -> None:
    expected = {
        "schemaVersion":1,
        "kind":"SOS_API36_SAME_APK_COMPATIBILITY_RECEIPT",
        "result":"PASS",
        "api36Pass":True,
        "sourceSha":SOURCE_SHA,
        "apkSha256":APK_SHA256,
        "p4ApkSha256":APK_SHA256,
        "installedApkSha256":APK_SHA256,
        "deviceClass":"EMULATOR",
        "roKernelQemu":"1",
        "androidSdk":36,
        "targetSdk":36,
        "p5Prerequisite":"PASS",
        "replacesCanonicalP5":False,
    }
    for key,value in expected.items():
        if receipt.get(key) != value:
            raise ContractError(f"{key} != {value!r}")
    bindings={
        "p5ReceiptSha256":p5_receipt_sha256,
        "runtimeSha256":runtime_sha256,
        "visualReviewSha256":visual_review_sha256,
    }
    for key,actual in bindings.items():
        value=receipt.get(key)
        if not isinstance(value,str) or HEX64.fullmatch(value) is None:
            raise ContractError(f"{key} missing/invalid")
        if value != actual:
            raise ContractError(f"{key} binding mismatch")
    checks=receipt.get("checks")
    if not isinstance(checks,dict):
        raise ContractError("checks missing")
    for key,value in REQUIRED_CHECKS.items():
        if checks.get(key) != value:
            raise ContractError(f"checks.{key} != {value}")
    if checks.get("realSmsSent") is not False:
        raise ContractError("checks.realSmsSent != false")

def validate_runtime(runtime: dict, p5_sha: str) -> None:
    expected={
        "schemaVersion":1,
        "kind":"SOS_API36_AUTOMATED_RUNTIME",
        "result":"AUTOMATED_PASS",
        "sourceSha":SOURCE_SHA,
        "apkSha256":APK_SHA256,
        "installedApkSha256":APK_SHA256,
        "p5ReceiptSha256":p5_sha,
        "deviceClass":"EMULATOR",
        "roKernelQemu":"1",
        "androidSdk":36,
        "targetSdk":36,
    }
    for key,value in expected.items():
        if runtime.get(key) != value:
            raise ContractError(f"runtime.{key} != {value!r}")
    required={
        "installLaunch":"PASS","installedExactApk":"PASS","launcherOnlyNavigation":"PASS",
        "gestureNavigation":"PASS","threeButtonNavigation":"PASS",
        "predictiveBackRuntimeTransition":"PASS","largeFont200Observed":"PASS",
        "darkModeObserved":"PASS","fatalCrash":"ABSENT","anr":"ABSENT",
    }
    checks=runtime.get("checks")
    if not isinstance(checks,dict):
        raise ContractError("runtime checks missing")
    for key,value in required.items():
        if checks.get(key) != value:
            raise ContractError(f"runtime.checks.{key} != {value}")
    if checks.get("realSmsSent") is not False:
        raise ContractError("runtime realSmsSent != false")

def validate_visual(root: Path, review: dict, runtime_sha: str) -> None:
    expected={
        "schemaVersion":1,
        "kind":"SOS_API36_VISUAL_REVIEW",
        "result":"PASS",
        "sourceSha":SOURCE_SHA,
        "apkSha256":APK_SHA256,
        "runtimeSha256":runtime_sha,
    }
    for key,value in expected.items():
        if review.get(key) != value:
            raise ContractError(f"visual.{key} != {value!r}")
    criteria=review.get("criteria")
    if not isinstance(criteria,dict):
        raise ContractError("visual criteria missing")
    for key in VISUAL_CRITERIA:
        if criteria.get(key) is not True:
            raise ContractError(f"visual criterion not PASS: {key}")
    hashes=review.get("visualEvidence")
    if not isinstance(hashes,dict) or set(hashes) != set(VISUAL_FILES):
        raise ContractError("visualEvidence set mismatch")
    for name in VISUAL_FILES:
        path=root/name
        if not path.is_file() or path.stat().st_size == 0:
            raise ContractError(f"visual evidence missing/empty: {name}")
        expected_hash=hashes.get(name)
        if not isinstance(expected_hash,str) or HEX64.fullmatch(expected_hash) is None:
            raise ContractError(f"visual evidence hash invalid: {name}")
        if sha256(path) != expected_hash:
            raise ContractError(f"visual evidence hash mismatch: {name}")

def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("API36_CONTRACT_FAIL: usage: api36_same_apk_contract_check.py RECEIPT P5_RECEIPT", file=sys.stderr)
        return 2
    receipt_path=Path(argv[1]).resolve()
    p5_path=Path(argv[2]).resolve()
    root=receipt_path.parent
    runtime_path=root/"API36_RUNTIME.json"
    review_path=root/"API36_VISUAL_REVIEW.json"
    for label,path in (
        ("API36 receipt",receipt_path),("P5 receipt",p5_path),
        ("API36 runtime",runtime_path),("API36 visual review",review_path),
    ):
        if not path.is_file() or path.stat().st_size == 0:
            print(f"API36_CONTRACT_FAIL: {label} missing/empty", file=sys.stderr)
            return 3

    # P5 prerequisite must be a self-contained copied bundle under this API36 evidence root.
    expected_p5=(root/"p5-prerequisite"/"P5_RECEIPT.json").resolve()
    if p5_path != expected_p5:
        print("API36_CONTRACT_FAIL: P5 receipt must come from local p5-prerequisite bundle", file=sys.stderr)
        return 4

    repo=Path(__file__).resolve().parents[1]
    p5_contract=repo/"ci"/"p5_receipt_contract_check.sh"
    completed=subprocess.run(["bash",str(p5_contract),str(p5_path)],text=True,capture_output=True)
    if completed.returncode != 0:
        detail=(completed.stderr or completed.stdout).strip()
        print(f"API36_CONTRACT_FAIL: canonical P5 prerequisite rejected: {detail}", file=sys.stderr)
        return 5

    try:
        p5_sha=sha256(p5_path)
        runtime=load_json(runtime_path)
        review=load_json(review_path)
        receipt=load_json(receipt_path)
        validate_runtime(runtime,p5_sha)
        runtime_sha=sha256(runtime_path)
        validate_visual(root,review,runtime_sha)
        review_sha=sha256(review_path)
        validate_receipt(receipt,p5_sha,runtime_sha,review_sha)
    except (OSError,ContractError) as exc:
        print(f"API36_CONTRACT_FAIL: {exc}", file=sys.stderr)
        return 6

    print(
        "API36_CONTRACT_PASS "
        f"source_sha={SOURCE_SHA} apk_sha256={APK_SHA256} "
        f"p5_receipt_sha256={p5_sha} runtime_sha256={runtime_sha} "
        f"visual_review_sha256={review_sha} sdk=36"
    )
    return 0

if __name__=="__main__":
    raise SystemExit(main(sys.argv))
