#!/usr/bin/env python3
from __future__ import annotations
import copy

SOURCE="af6f71cc14e8721022f0e1aa442d11b9b4d52223"
APK="c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"

BASE={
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
  "hashBoundVisualEvidence":True,
  "visualEvidenceSha256":["0"*64,"1"*64],
  "p6Status":"FINAL_PASS_RECOVERED"
}

EXACT={k:v for k,v in BASE.items() if k not in {"visualEvidenceSha256","p6Status"}}

def valid(r):
    for k,v in EXACT.items():
        if r.get(k)!=v:
            return False
    shots=r.get("visualEvidenceSha256")
    if not isinstance(shots,list) or len(shots)<2:
        return False
    for h in shots:
        if not isinstance(h,str) or len(h)!=64 or any(c not in "0123456789abcdefABCDEF" for c in h):
            return False
    return r.get("p6Status")=="FINAL_PASS_RECOVERED"

assert valid(copy.deepcopy(BASE))
for key,bad in [
  ("result","PARTIAL_PASS"),
  ("androidSdk",35),
  ("hardwareRuntime",False),
  ("sameExactFrozenApk",False),
  ("installedApkRehashPass",False),
  ("gestureNavigationPass",False),
  ("threeButtonNavigationPass",False),
  ("predictiveBackPass",False),
  ("edgeToEdgePass",False),
  ("darkModePass",False),
  ("font200PercentPass",False),
  ("noCrashAnr",False),
  ("realSmsSentDuringApi36",True),
  ("carrierSmsEventsDuringApi36",1),
  ("hashBoundVisualEvidence",False),
  ("p6Status","PARTIAL_PASS")
]:
    x=copy.deepcopy(BASE); x[key]=bad; assert not valid(x), key
x=copy.deepcopy(BASE); x["apkSha256"]="f"*64; assert not valid(x)
x=copy.deepcopy(BASE); x["installedApkSha256"]="f"*64; assert not valid(x)
x=copy.deepcopy(BASE); x["visualEvidenceSha256"]=["0"*64]; assert not valid(x)
print("API36_PHYSICAL_VALIDATOR_REGRESSION_PASS")
