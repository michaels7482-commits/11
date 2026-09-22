#!/usr/bin/env python3
from __future__ import annotations
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
FINALIZER=ROOT/"tools/finalize_p5_visual_review.py"
FILES=("p5-final.png","p5-final.xml","p5-fallback.png","p5-fallback.xml","P5_VISUAL_STATE.txt")

def sha256(p: Path)->str:
    h=hashlib.sha256()
    h.update(p.read_bytes())
    return h.hexdigest()

def make_fixture(root: Path)->None:
    receipt={
        "schemaVersion":1,
        "kind":"SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT",
        "result":"PASS",
        "p5Pass":True,
        "p6Eligible":True,
        "sourceSha":"af6f71cc14e8721022f0e1aa442d11b9b4d52223",
        "apkSha256":"c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734",
        "startedUtc":"2026-09-22T00:00:00Z",
    }
    rp=root/"P5_RECEIPT.json"
    rp.write_text(json.dumps(receipt,sort_keys=True)+"\n",encoding="utf-8")
    for idx,name in enumerate(FILES):
        (root/name).write_bytes(f"fixture-{idx}-{name}".encode())
    review={
        "schemaVersion":1,
        "kind":"SOS_P5_VISUAL_REVIEW",
        "result":"REVIEW_REQUIRED",
        "sourceSha":receipt["sourceSha"],
        "apkSha256":receipt["apkSha256"],
        "startedUtc":receipt["startedUtc"],
        "p5ReceiptSha256":sha256(rp),
        "visualEvidence":{name:sha256(root/name) for name in FILES},
        "criteria":{
            "noTextClipping":False,
            "noTextOverlap":False,
            "noHiddenPrimaryActions":False,
            "trafficLightButtonsVisible":False,
            "rtlHebrewReadable":False,
            "darkModeUsable":False,
            "fallbackComposerReadable":False,
        },
        "reviewNotes":"",
    }
    (root/"P5_VISUAL_REVIEW.json").write_text(json.dumps(review,sort_keys=True)+"\n",encoding="utf-8")

def run(root:Path,*args:str)->subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable,str(FINALIZER),str(root),*args],capture_output=True,text=True)

def main()->None:
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        make_fixture(root)

        p=run(root,"--review-notes","Actual inspection notes are long enough for the test.")
        if p.returncode==0 or "explicit --approve-after-visual-inspection" not in (p.stdout+p.stderr):
            raise SystemExit("P5_VISUAL_FINALIZER_TEST_FAIL: missing-attestation path did not fail closed")

        (root/"p5-final.png").write_bytes(b"tampered")
        p=run(root,"--approve-after-visual-inspection","--review-notes","Actual inspection notes are long enough for the test.")
        if p.returncode==0 or "visual evidence changed since template creation" not in (p.stdout+p.stderr):
            raise SystemExit("P5_VISUAL_FINALIZER_TEST_FAIL: evidence-drift path did not fail closed")

        make_fixture(root)
        p=run(root,"--approve-after-visual-inspection","--review-notes","Synthetic regression fixture visually attested by explicit test caller.")
        if p.returncode!=0:
            raise SystemExit("P5_VISUAL_FINALIZER_TEST_FAIL: valid explicit finalization rejected: "+p.stdout+p.stderr)
        review=json.loads((root/"P5_VISUAL_REVIEW.json").read_text(encoding="utf-8"))
        if review.get("result")!="PASS" or review.get("reviewAttestation")!="explicit_visual_inspection_completed":
            raise SystemExit("P5_VISUAL_FINALIZER_TEST_FAIL: PASS attestation not persisted")
        if not all(review.get("criteria",{}).values()):
            raise SystemExit("P5_VISUAL_FINALIZER_TEST_FAIL: criteria not all true after explicit finalization")

    print("P5_VISUAL_FINALIZER_TEST_PASS")

if __name__=="__main__":
    main()
