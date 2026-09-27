#!/usr/bin/env python3
from __future__ import annotations
import hashlib,json,re,sys
from pathlib import Path

SOURCE="af6f71cc14e8721022f0e1aa442d11b9b4d52223"
APK="c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"

def fail(m): raise SystemExit("P6_RECOVERY_FAIL: "+m)
def sha256(p):
    h=hashlib.sha256()
    with open(p,"rb") as f:
        for c in iter(lambda:f.read(1024*1024),b""): h.update(c)
    return h.hexdigest()

def main():
    if len(sys.argv)!=3: fail("usage: validator RECEIPT EVIDENCE_DIR")
    rp=Path(sys.argv[1]); root=Path(sys.argv[2])
    r=json.loads(rp.read_text(encoding="utf-8"))
    exact={
      "schemaVersion":1,
      "kind":"SOS_P6_PHYSICAL_CARRIER_RECOVERY_RECEIPT",
      "result":"PASS",
      "p6Pass":True,
      "sourceSha":SOURCE,
      "apkSha256":APK,
      "deviceClass":"PHYSICAL_ANDROID",
      "androidSdk":36,
      "smsSentCallback":"OK",
      "processResilientJournalRecorded":True,
      "guardRetained":True,
      "recipientReceiptOperatorConfirmed":True,
      "recipientObservedSmsCount":1,
      "duplicateResendObserved":False,
      "realSmsSent":True,
      "evidenceMode":"PROCESS_RESILIENT_RECOVERY"
    }
    for k,v in exact.items():
        if r.get(k)!=v: fail(f"{k} mismatch")
    required={
      "P6_STATUS.txt":"2c593f25dc45c676857fb910d9b074ebb8214835cc643223736cf7bf183bd5a0",
      "P6_DEVICE_FACTS.txt":"1e78dcc622bd4cb8eff00659ddb0a53a286579b7b69602b85649663302594f48",
      "P6_INSTALLER_IDENTITY.txt":"8dbcee1d8dfe74b4fbb3bdd770cb3bccbc28e5f504c4282383a1b333b6cc292f",
      "P6_SEND_SMS_GRANTABILITY.txt":"821316246aa0a0427cba1e08a9ae0e1d8c09c0b129c37515858f807a365fda85",
      "P6_CARRIER_LOGCAT.txt":"0cd3bb8e0144d965459a63f384c10003891b2689c979989edd8faea0f6b6c126",
      "P6_FINAL_INSTALLED_BASE.apk":APK,
    }
    for n,d in required.items():
        p=root/n
        if not p.is_file(): fail("missing "+n)
        if sha256(p)!=d: fail("hash mismatch "+n)
    facts=(root/"P6_DEVICE_FACTS.txt").read_text(encoding="utf-8",errors="replace")
    for needle in (
      "model=SM-S901E","sdk=36","physical_device_gate=PASS","sim_presence_gate=PASS",
      "installer_identity_gate=PASS","send_sms_grantability_gate=PASS","send_sms_held_gate=PASS",
      "source_sha="+SOURCE,"apk_sha256="+APK
    ):
        if needle not in facts: fail("facts missing "+needle)
    log=(root/"P6_CARRIER_LOGCAT.txt").read_text(encoding="utf-8",errors="replace")
    if log.count("ONE_PRESS_SMS_OUTCOME_JOURNAL=RECORDED")!=1: fail("journal marker count")
    if log.count("ONE_PRESS_SMS_RESULT=OK;PROCESS_RESILIENT=1;GUARD_RETAINED=1")!=1: fail("process-resilient OK missing")
    for bad in ("UNCERTAIN_TIMEOUT","DISPATCH_ERROR=","FAILED_CODE_","EXPLICIT_RESEND_REQUESTED=1"):
        if bad in log: fail("forbidden marker "+bad)
    print("P6_RECOVERY_PASS")

if __name__=="__main__": main()
