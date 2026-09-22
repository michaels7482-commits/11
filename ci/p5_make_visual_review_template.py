#!/usr/bin/env python3
"""Create a hash-bound P5 visual-review sidecar template from captured evidence."""
from __future__ import annotations
import hashlib
import json
import sys
from pathlib import Path

FILES=("p5-final.png","p5-final.xml","p5-fallback.png","p5-fallback.xml","P5_VISUAL_STATE.txt")
CRITERIA=(
    "noTextClipping","noTextOverlap","noHiddenPrimaryActions",
    "trafficLightButtonsVisible","rtlHebrewReadable","darkModeUsable",
    "fallbackComposerReadable",
)

def fail(msg: str) -> "None":
    raise SystemExit(f"P5_VISUAL_TEMPLATE_FAIL: {msg}")

def sha256(path: Path) -> str:
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()

if len(sys.argv) not in (2,3):
    fail("usage: p5_make_visual_review_template.py <evidence-dir> [output-json]")

root=Path(sys.argv[1]).resolve()
receipt_path=root/"P5_RECEIPT.json"
out=Path(sys.argv[2]).resolve() if len(sys.argv)==3 else root/"P5_VISUAL_REVIEW.json"
if not receipt_path.is_file():
    fail("P5_RECEIPT.json missing")
try:
    receipt=json.loads(receipt_path.read_text(encoding="utf-8"))
except Exception as exc:
    fail(f"invalid P5 receipt: {exc}")
source=receipt.get("sourceSha")
apk=receipt.get("apkSha256")
started_utc=receipt.get("startedUtc")
receipt_hash=sha256(receipt_path)
if not isinstance(started_utc,str) or not started_utc:
    fail("receipt startedUtc missing/invalid")
if not isinstance(source,str) or len(source)!=40:
    fail("receipt sourceSha missing/invalid")
if not isinstance(apk,str) or len(apk)!=64:
    fail("receipt apkSha256 missing/invalid")

hashes={}
for name in FILES:
    path=root/name
    if not path.is_file() or path.stat().st_size==0:
        fail(f"required visual evidence missing/empty: {name}")
    hashes[name]=sha256(path)

review={
    "schemaVersion":1,
    "kind":"SOS_P5_VISUAL_REVIEW",
    "result":"REVIEW_REQUIRED",
    "sourceSha":source,
    "apkSha256":apk,
    "startedUtc":started_utc,
    "p5ReceiptSha256":receipt_hash,
    "visualEvidence":hashes,
    "criteria":{key:False for key in CRITERIA},
    "reviewNotes":"",
}
out.parent.mkdir(parents=True,exist_ok=True)
out.write_text(json.dumps(review,ensure_ascii=False,indent=2,sort_keys=True)+"\n",encoding="utf-8")
print(f"P5_VISUAL_TEMPLATE_READY output={out}")
