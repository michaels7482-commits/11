#!/usr/bin/env python3
from __future__ import annotations
import json, sys
from pathlib import Path

SOURCE="af6f71cc14e8721022f0e1aa442d11b9b4d52223"
APK="c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"

def fail(msg):
    raise SystemExit("API36_PHYSICAL_FAIL: "+msg)

def main():
    if len(sys.argv)!=2:
        fail("usage: validator RECEIPT")
    r=json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    exact={
      "schemaVersion":1,
      "kind":"SOS_API36_PHYSICAL_COMPAT_RECEIPT",
      "result":"PASS",
      "sourceSha":SOURCE,
      "apkSha256":APK,
      "deviceClass":"PHYSICAL_ANDROID",
      "deviceModel":"SM-S901E",
      "androidSdk":36,
      "hardwareRuntime":True,
      "sameExactFrozenApk":True,
      "installedApkRehashPass":True,
      "installedApkSha256":APK,
      "gestureNavigationPass":True,
      "threeButtonNavigationPass":True,
      "predictiveBackPass":True,
      "edgeToEdgePass":True,
      "darkModePass":True,
      "font200PercentPass":True,
      "noCrashAnr":True,
      "realSmsSentDuringApi36":False,
      "carrierSmsEventsDuringApi36":0,
      "hashBoundVisualEvidence":True
    }
    for k,v in exact.items():
        if r.get(k)!=v:
            fail(f"{k} mismatch")
    shots=r.get("visualEvidenceSha256")
    if not isinstance(shots,list) or len(shots)<2:
        fail("visualEvidenceSha256 requires >=2 hashes")
    for h in shots:
        if not isinstance(h,str) or len(h)!=64 or any(c not in "0123456789abcdefABCDEF" for c in h):
            fail("invalid visual evidence hash")
    if r.get("p6Status")!="FINAL_PASS_RECOVERED":
        fail("P6 final recovered binding missing")
    print("API36_PHYSICAL_PASS")

if __name__=="__main__":
    main()
