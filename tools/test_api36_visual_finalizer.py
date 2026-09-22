#!/usr/bin/env python3
from __future__ import annotations
import hashlib, json, subprocess, sys, tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
FINALIZER=ROOT/"tools/finalize_api36_visual_review.py"
FILES=(
    "api36-gesture-home.png","api36-gesture-home.xml",
    "api36-threebutton-home.png","api36-threebutton-home.xml",
    "api36-large-dark.png","api36-large-dark.xml",
    "api36-predictive-back.mp4","API36_NAV_STATE.txt","API36_DEVICE.txt",
)
CRITERIA=(
    "predictiveBackTransitionUsable","edgeToEdgeGesturalSafe",
    "edgeToEdgeThreeButtonSafe","largeFont200Readable","darkModeUsable",
    "noTextClipping","noTextOverlap","noHiddenPrimaryActions","rtlHebrewReadable",
)
SOURCE="af6f71cc14e8721022f0e1aa442d11b9b4d52223"
APK="c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"

def sha256(p:Path)->str:
    h=hashlib.sha256(); h.update(p.read_bytes()); return h.hexdigest()

def fixture(root:Path)->None:
    runtime={
        "schemaVersion":1,"kind":"SOS_API36_AUTOMATED_RUNTIME","result":"AUTOMATED_PASS",
        "sourceSha":SOURCE,"apkSha256":APK,"installedApkSha256":APK,
        "deviceClass":"EMULATOR","roKernelQemu":"1","androidSdk":36,"targetSdk":36,
        "p5ReceiptSha256":"0"*64,"checks":{"realSmsSent":False},
    }
    rp=root/"API36_RUNTIME.json"
    rp.write_text(json.dumps(runtime,sort_keys=True)+"\n",encoding="utf-8")
    for i,n in enumerate(FILES): (root/n).write_bytes(f"fixture-{i}-{n}".encode())
    review={
        "schemaVersion":1,"kind":"SOS_API36_VISUAL_REVIEW","result":"REVIEW_REQUIRED",
        "sourceSha":SOURCE,"apkSha256":APK,"runtimeSha256":sha256(rp),
        "visualEvidence":{n:sha256(root/n) for n in FILES},
        "criteria":{k:False for k in CRITERIA},"reviewNotes":"",
    }
    (root/"API36_VISUAL_REVIEW.json").write_text(json.dumps(review,sort_keys=True)+"\n",encoding="utf-8")

def run(root:Path,*args:str):
    return subprocess.run([sys.executable,str(FINALIZER),str(root),*args],capture_output=True,text=True)

def main()->None:
    with tempfile.TemporaryDirectory() as td:
        root=Path(td); fixture(root)
        p=run(root,"--review-notes","Actual inspection notes are long enough for regression testing.")
        if p.returncode==0 or "explicit --approve-after-visual-inspection" not in (p.stdout+p.stderr):
            raise SystemExit("API36_VISUAL_FINALIZER_TEST_FAIL: missing attestation did not fail")
        (root/"api36-gesture-home.png").write_bytes(b"tampered")
        p=run(root,"--approve-after-visual-inspection","--review-notes","Actual inspection notes are long enough for regression testing.")
        if p.returncode==0 or "visual evidence changed since template creation" not in (p.stdout+p.stderr):
            raise SystemExit("API36_VISUAL_FINALIZER_TEST_FAIL: evidence drift did not fail")
        fixture(root)
        p=run(root,"--approve-after-visual-inspection","--review-notes","Synthetic fixture explicitly inspected for regression boundary validation.")
        if p.returncode!=0:
            raise SystemExit("API36_VISUAL_FINALIZER_TEST_FAIL: valid finalization rejected: "+p.stdout+p.stderr)
        review=json.loads((root/"API36_VISUAL_REVIEW.json").read_text(encoding="utf-8"))
        if review.get("result")!="PASS" or review.get("reviewAttestation")!="explicit_visual_inspection_completed":
            raise SystemExit("API36_VISUAL_FINALIZER_TEST_FAIL: PASS attestation missing")
        if not all(review.get("criteria",{}).values()):
            raise SystemExit("API36_VISUAL_FINALIZER_TEST_FAIL: criteria not all true")
    print("API36_VISUAL_FINALIZER_TEST_PASS")

if __name__=="__main__": main()
