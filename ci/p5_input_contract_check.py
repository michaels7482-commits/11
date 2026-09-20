#!/usr/bin/env python3
"""Fail-closed binding of P5 input to canonical RC state, P4 receipt, and APK bytes."""
from __future__ import annotations
import hashlib
import json
import re
import sys
from pathlib import Path

HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")

def fail(msg: str) -> "None":
    raise SystemExit(f"P5_INPUT_CONTRACT_FAIL: {msg}")

def load(path: Path) -> dict:
    try:
        value=json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"cannot read JSON {path}: {exc}")
    if not isinstance(value,dict):
        fail(f"JSON root must be object: {path}")
    return value

def sha256(path: Path) -> str:
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()

if len(sys.argv) != 4:
    fail("usage: p5_input_contract_check.py <SOS_RC_STATE.json> <P4_INDEPENDENT_RECEIPT.json> <apk>")

state_path, receipt_path, apk_path = map(Path, sys.argv[1:])
if not apk_path.is_file() or apk_path.stat().st_size == 0:
    fail("APK missing/empty")
state=load(state_path)
receipt=load(receipt_path)
rc=state.get("currentRc")
if not isinstance(rc,dict):
    fail("currentRc missing")
source=rc.get("sha")
canonical_apk=rc.get("apkSha256")
if not isinstance(source,str) or HEX40.fullmatch(source) is None:
    fail("currentRc.sha missing/invalid")
if not isinstance(canonical_apk,str) or HEX64.fullmatch(canonical_apk) is None:
    fail("currentRc.apkSha256 missing/invalid")
if rc.get("p4Result") != "PASS":
    fail("currentRc.p4Result != PASS")
if receipt.get("kind") != "SOS_P4_INDEPENDENT_EVIDENCE_RECEIPT" or receipt.get("result") != "PASS":
    fail("independent P4 receipt is not PASS")
if receipt.get("promotionEligible") is not True or receipt.get("independentRetrievalVerified") is not True:
    fail("independent P4 receipt is not promotable/retrieval-verified")
if receipt.get("sourceSha") != source:
    fail("P4 receipt sourceSha does not match currentRc.sha")
apk=receipt.get("apk")
if not isinstance(apk,dict):
    fail("P4 receipt apk object missing")
receipt_apk=apk.get("sha256")
if receipt_apk != canonical_apk:
    fail("P4 receipt APK hash does not match currentRc.apkSha256")
actual=sha256(apk_path)
if actual != canonical_apk:
    fail("APK bytes do not match currentRc.apkSha256")
print(f"P5_INPUT_CONTRACT_PASS source_sha={source} apk_sha256={actual}")
