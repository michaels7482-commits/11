#!/usr/bin/env python3
from __future__ import annotations
from pathlib import Path
import hashlib, json, re, sys

EXPECTED_SOURCE="af6f71cc14e8721022f0e1aa442d11b9b4d52223"
EXPECTED_APK="c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"

def fail(msg: str) -> None:
    raise SystemExit("P6_RECEIPT_CONTRACT_FAIL: " + msg)

def sha256(path: Path) -> str:
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

def main() -> None:
    if len(sys.argv) != 3:
        fail("usage: check_p6_carrier_receipt.py <receipt> <evidence-dir>")
    receipt=Path(sys.argv[1])
    root=Path(sys.argv[2])
    if not receipt.is_file():
        fail("receipt missing")
    if not root.is_dir():
        fail("evidence dir missing")

    try:
        r=json.loads(receipt.read_text(encoding="utf-8"))
    except Exception as e:
        fail(f"receipt JSON invalid: {e}")

    exact={
        "schemaVersion":1,
        "kind":"SOS_P6_PHYSICAL_CARRIER_ACCEPTANCE_RECEIPT",
        "result":"PASS",
        "p6Pass":True,
        "sourceSha":EXPECTED_SOURCE,
        "apkSha256":EXPECTED_APK,
        "deviceClass":"PHYSICAL_ANDROID",
        "installerIdentityVerified":True,
        "sendSmsGrantabilityVerified":True,
        "sendSmsHeldVerified":True,
        "targetCanonicalized":True,
        "smsDispatchRequested":True,
        "smsSentCallback":"OK",
        "smsDeliveryReceiptAvailable":False,
        "recipientReceiptOperatorConfirmed":True,
        "duplicateDispatchCount":1,
        "realSmsSent":True,
    }
    for key,value in exact.items():
        if r.get(key) != value:
            fail(f"{key} mismatch: {r.get(key)!r} != {value!r}")

    if not isinstance(r.get("generatedUtc"),str) or not r["generatedUtc"].strip():
        fail("generatedUtc missing")
    sdk=str(r.get("androidSdk",""))
    if not re.fullmatch(r"[0-9]+",sdk):
        fail("androidSdk missing/invalid")
    sim_state=r.get("simState")
    if not isinstance(sim_state,str):
        fail("simState missing/invalid")
    sim_upper=sim_state.upper()
    if "READY" not in sim_upper and "LOADED" not in sim_upper:
        fail("simState is neither READY nor LOADED")
    if "LOADED" in sim_upper and "READY" not in sim_upper:
        facts=(root/"P6_DEVICE_FACTS.txt").read_text(encoding="utf-8",errors="replace")
        if re.search(r"(?m)^voice_in_service=1\s*$",facts) is None:
            fail("LOADED SIM lacks in-service voice proof")
        if re.search(r"(?m)^sms_service_available=1\s*$",facts) is None:
            fail("LOADED SIM lacks SMS-service proof")
    if not isinstance(r.get("model"),str) or not r["model"].strip():
        fail("model missing")

    evidence=r.get("evidenceSha256")
    if not isinstance(evidence,dict):
        fail("evidenceSha256 missing")
    required=(
        "P6_STATUS.txt",
        "P6_DEVICE_FACTS.txt",
        "P6_INSTALLER_IDENTITY.txt",
        "P6_SEND_SMS_GRANTABILITY.txt",
        "P6_CARRIER_LOGCAT.txt",
        "P6_CARRIER_OPERATOR_STEP.txt",
        "P6_FINAL_INSTALLED_BASE.apk",
    )
    if set(evidence) != set(required):
        fail("evidence set mismatch")
    for name in required:
        digest=evidence.get(name)
        if not isinstance(digest,str) or re.fullmatch(r"[0-9a-f]{64}",digest) is None:
            fail(f"invalid evidence digest: {name}")
        path=root/name
        if not path.is_file():
            fail(f"evidence missing: {name}")
        if sha256(path) != digest:
            fail(f"evidence hash mismatch: {name}")

    if sha256(root/"P6_FINAL_INSTALLED_BASE.apk") != EXPECTED_APK:
        fail("final installed APK does not match canonical APK")

    status=(root/"P6_STATUS.txt").read_text(encoding="utf-8",errors="replace")
    for line in (
        "result=PARTIAL_PASS",
        "p6_pass=0",
        "physical_device_verified=1",
        "sim_ready_verified=1",
        "physical_installed_exact_apk_verified=1",
        "installer_identity_verified=1",
        "send_sms_grantability_verified=1",
        "send_sms_held_verified=1",
        "carrier_sms_acceptance_verified=0",
    ):
        if re.search(r"(?m)^"+re.escape(line)+r"\s*$",status) is None:
            fail(f"pre-carrier status missing: {line}")

    grant=(root/"P6_SEND_SMS_GRANTABILITY.txt").read_text(encoding="utf-8",errors="replace")
    if re.search(r"(?m)^after=granted\s*$",grant) is None:
        fail("SEND_SMS held-state evidence missing")

    log=(root/"P6_CARRIER_LOGCAT.txt").read_text(encoding="utf-8",errors="replace")
    if log.count("ONE_PRESS_SMS_DISPATCH_REQUESTED") != 1:
        fail("expected exactly one dispatch request marker")
    if log.count("ONE_PRESS_SMS_RESULT=OK") != 1:
        fail("expected exactly one OK result marker")
    if "ONE_PRESS_TARGET_CANONICALIZED=1" not in log:
        fail("target canonicalized marker missing")
    forbidden=(
        "ONE_PRESS_SMS_RESULT=UNCERTAIN_TIMEOUT",
        "ONE_PRESS_SMS_DISPATCH_ERROR=",
        "ONE_PRESS_SMS_RESULT=FAILED_CODE_",
        "ONE_PRESS_EXPLICIT_RESEND_REQUESTED=1",
    )
    for needle in forbidden:
        if needle in log:
            fail(f"forbidden carrier evidence marker present: {needle}")

    print("P6_RECEIPT_CONTRACT_PASS")

if __name__=="__main__":
    main()
