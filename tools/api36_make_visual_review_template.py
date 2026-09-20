#!/usr/bin/env python3
from __future__ import annotations
import hashlib, json, sys
from pathlib import Path

FILES=(
    "api36-gesture-home.png","api36-gesture-home.xml",
    "api36-threebutton-home.png","api36-threebutton-home.xml",
    "api36-large-dark.png","api36-large-dark.xml",
    "api36-predictive-back.mp4","API36_NAV_STATE.txt","API36_DEVICE.txt",
)
CRITERIA=(
    "predictiveBackTransitionUsable",
    "edgeToEdgeGesturalSafe",
    "edgeToEdgeThreeButtonSafe",
    "largeFont200Readable",
    "darkModeUsable",
    "noTextClipping",
    "noTextOverlap",
    "noHiddenPrimaryActions",
    "rtlHebrewReadable",
)
SOURCE="af6f71cc14e8721022f0e1aa442d11b9b4d52223"
APK="c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"

def fail(msg):
    raise SystemExit("API36_VISUAL_TEMPLATE_FAIL: "+msg)

def sha256(path:Path)->str:
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

def main():
    if len(sys.argv) not in (2,3):
        fail("usage: api36_make_visual_review_template.py <evidence-dir> [output-json]")
    root=Path(sys.argv[1]).resolve()
    runtime=root/"API36_RUNTIME.json"
    if not runtime.is_file():
        fail("API36_RUNTIME.json missing")
    try:
        r=json.loads(runtime.read_text(encoding="utf-8"))
    except Exception as e:
        fail(f"runtime JSON invalid: {e}")
    if r.get("result")!="AUTOMATED_PASS" or r.get("sourceSha")!=SOURCE or r.get("apkSha256")!=APK:
        fail("runtime identity/result mismatch")
    hashes={}
    for name in FILES:
        p=root/name
        if not p.is_file() or p.stat().st_size==0:
            fail(f"required evidence missing/empty: {name}")
        hashes[name]=sha256(p)
    review={
        "schemaVersion":1,
        "kind":"SOS_API36_VISUAL_REVIEW",
        "result":"REVIEW_REQUIRED",
        "sourceSha":SOURCE,
        "apkSha256":APK,
        "runtimeSha256":sha256(runtime),
        "visualEvidence":hashes,
        "criteria":{k:False for k in CRITERIA},
        "reviewNotes":"",
    }
    out=Path(sys.argv[2]).resolve() if len(sys.argv)==3 else root/"API36_VISUAL_REVIEW.json"
    out.write_text(json.dumps(review,ensure_ascii=False,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(f"API36_VISUAL_TEMPLATE_READY output={out}")

if __name__=="__main__":
    main()
