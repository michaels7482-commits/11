#!/usr/bin/env python3
from __future__ import annotations
import argparse, datetime as dt, hashlib, json
from pathlib import Path

SOURCE="af6f71cc14e8721022f0e1aa442d11b9b4d52223"
APK="c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"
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

def fail(msg:str)->None:
    raise SystemExit("API36_VISUAL_FINALIZE_FAIL: "+msg)

def sha256(path:Path)->str:
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def main()->None:
    ap=argparse.ArgumentParser()
    ap.add_argument("evidence_dir")
    ap.add_argument("--approve-after-visual-inspection",action="store_true")
    ap.add_argument("--review-notes",required=True)
    ns=ap.parse_args()

    if not ns.approve_after_visual_inspection:
        fail("explicit --approve-after-visual-inspection attestation is required")
    notes=ns.review_notes.strip()
    if len(notes)<20:
        fail("review notes must describe the actual visual inspection")

    root=Path(ns.evidence_dir).resolve()
    runtime_path=root/"API36_RUNTIME.json"
    review_path=root/"API36_VISUAL_REVIEW.json"
    if not runtime_path.is_file() or not review_path.is_file():
        fail("runtime or visual-review template missing")

    try:
        runtime=json.loads(runtime_path.read_text(encoding="utf-8"))
        review=json.loads(review_path.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"invalid JSON: {exc}")

    if runtime.get("sourceSha")!=SOURCE or runtime.get("apkSha256")!=APK or runtime.get("result")!="AUTOMATED_PASS":
        fail("runtime identity/result mismatch")
    if review.get("schemaVersion")!=1 or review.get("kind")!="SOS_API36_VISUAL_REVIEW":
        fail("unexpected visual-review schema/kind")
    if review.get("result")!="REVIEW_REQUIRED":
        fail("visual review is not in REVIEW_REQUIRED state")
    if review.get("sourceSha")!=SOURCE or review.get("apkSha256")!=APK:
        fail("visual review source/APK mismatch")
    if review.get("runtimeSha256")!=sha256(runtime_path):
        fail("runtime hash binding mismatch")

    expected=review.get("visualEvidence")
    if not isinstance(expected,dict) or set(expected)!=set(FILES):
        fail("visualEvidence set mismatch")
    for name in FILES:
        p=root/name
        if not p.is_file() or p.stat().st_size==0:
            fail(f"visual evidence missing/empty: {name}")
        if expected.get(name)!=sha256(p):
            fail(f"visual evidence changed since template creation: {name}")

    criteria=review.get("criteria")
    if not isinstance(criteria,dict) or set(criteria)!=set(CRITERIA):
        fail("visual criteria set mismatch")
    if any(criteria.get(k) is not False for k in CRITERIA):
        fail("template criteria were already modified before finalization")

    review["criteria"]={k:True for k in CRITERIA}
    review["result"]="PASS"
    review["reviewNotes"]=notes
    review["reviewedUtc"]=dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00","Z")
    review["reviewAttestation"]="explicit_visual_inspection_completed"
    review_path.write_text(json.dumps(review,ensure_ascii=False,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(f"API36_VISUAL_REVIEW_FINALIZED output={review_path} sha256={sha256(review_path)}")

if __name__=="__main__":
    main()
