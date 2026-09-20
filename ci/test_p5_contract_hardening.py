#!/usr/bin/env python3
"""Offline regression tests for P5 canonical input and visual-review fail-closed contracts."""
from __future__ import annotations
import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE=Path(__file__).resolve().parent
INPUT=HERE/"p5_input_contract_check.py"
FINALIZE=HERE/"p5_finalize_after_visual_review.py"
CONTRACT=HERE/"p5_receipt_contract_check.sh"
SOURCE="a"*40
APK_BYTES=b"canonical-p5-test-fixture"
APK_SHA=hashlib.sha256(APK_BYTES).hexdigest()
VISUAL=("p5-final.png","p5-final.xml","p5-fallback.png","p5-fallback.xml")
CRITERIA=(
    "noTextClipping","noTextOverlap","noHiddenPrimaryActions",
    "trafficLightButtonsVisible","rtlHebrewReadable","darkModeUsable",
    "fallbackComposerReadable",
)

class P5ContractHardening(unittest.TestCase):
    def fixture(self, root: Path):
        apk=root/"app.apk"; apk.write_bytes(APK_BYTES)
        state={"currentRc":{"sha":SOURCE,"apkSha256":APK_SHA,"p4Result":"PASS"}}
        receipt={
            "schemaVersion":1,"kind":"SOS_P4_INDEPENDENT_EVIDENCE_RECEIPT",
            "result":"PASS","promotionEligible":True,"independentRetrievalVerified":True,
            "sourceSha":SOURCE,"apk":{"file":"app.apk","sha256":APK_SHA},
        }
        (root/"state.json").write_text(json.dumps(state),encoding="utf-8")
        (root/"p4.json").write_text(json.dumps(receipt),encoding="utf-8")
        return apk

    def provisional(self):
        return {
            "schemaVersion":1,"kind":"SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT",
            "result":"PASS","p5Pass":True,"sourceSha":SOURCE,
            "apkSha256":APK_SHA,"p4ApkSha256":APK_SHA,"installedApkSha256":APK_SHA,
            "deviceClass":"EMULATOR","p6Eligible":True,
            "checks":{
                "installLaunch":"PASS","installedExactApk":"PASS",
                "privateTargetPersistence":"PASS","redInAppTarget":"PASS",
                "permissionDeniedSafeFallback":"PASS","permissionDeniedFallbackActivity":"PASS",
                "permissionDeniedFallbackExactTargetMessage":"PASS",
                "accessibilityLargeDark":"PASS",
                "unexpectedSensitivePermissions":"ABSENT","fatalCrash":"ABSENT",
                "realSmsSent":False,
            },
        }

    def test_input_contract_accepts_exact_canonical_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); apk=self.fixture(root)
            p=subprocess.run(["python3",str(INPUT),str(root/"state.json"),str(root/"p4.json"),str(apk)],
                             capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stderr)
            self.assertIn("P5_INPUT_CONTRACT_PASS",p.stdout)

    def test_input_contract_rejects_receipt_hash_not_in_current_rc(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); apk=self.fixture(root)
            x=json.loads((root/"p4.json").read_text())
            x["apk"]["sha256"]="b"*64
            (root/"p4.json").write_text(json.dumps(x))
            p=subprocess.run(["python3",str(INPUT),str(root/"state.json"),str(root/"p4.json"),str(apk)],
                             capture_output=True,text=True)
            self.assertNotEqual(p.returncode,0)
            self.assertIn("does not match currentRc.apkSha256",p.stderr)

    def make_visual(self, root: Path):
        ev=root/"evidence"; ev.mkdir()
        hashes={}
        for i,name in enumerate(VISUAL):
            p=ev/name; p.write_bytes((name+str(i)).encode())
            hashes[name]=hashlib.sha256(p.read_bytes()).hexdigest()
        review={
            "schemaVersion":1,"kind":"SOS_P5_VISUAL_REVIEW","result":"PASS",
            "sourceSha":SOURCE,"apkSha256":APK_SHA,"visualEvidence":hashes,
            "criteria":{key:True for key in CRITERIA},
        }
        (root/"review.json").write_text(json.dumps(review),encoding="utf-8")
        (root/"provisional.json").write_text(json.dumps(self.provisional()),encoding="utf-8")
        return ev

    def test_finalizer_binds_visual_evidence_and_final_contract_passes(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); ev=self.make_visual(root); final=root/"final.json"
            p=subprocess.run(["python3",str(FINALIZE),str(root/"provisional.json"),str(root/"review.json"),str(ev),str(final)],
                             capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stderr)
            c=subprocess.run(["bash",str(CONTRACT),str(final)],capture_output=True,text=True)
            self.assertEqual(c.returncode,0,c.stderr)
            self.assertIn("visual_review=BOUND",c.stdout)

    def test_finalizer_rejects_missing_visual_criterion(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); ev=self.make_visual(root)
            r=json.loads((root/"review.json").read_text())
            r["criteria"]["noTextClipping"]=False
            (root/"review.json").write_text(json.dumps(r))
            p=subprocess.run(["python3",str(FINALIZE),str(root/"provisional.json"),str(root/"review.json"),str(ev),str(root/"final.json")],
                             capture_output=True,text=True)
            self.assertNotEqual(p.returncode,0)
            self.assertIn("noTextClipping",p.stderr)

    def test_finalizer_rejects_tampered_visual_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); ev=self.make_visual(root)
            (ev/"p5-final.png").write_bytes(b"tampered")
            p=subprocess.run(["python3",str(FINALIZE),str(root/"provisional.json"),str(root/"review.json"),str(ev),str(root/"final.json")],
                             capture_output=True,text=True)
            self.assertNotEqual(p.returncode,0)
            self.assertIn("hash mismatch",p.stderr)

if __name__=="__main__":
    unittest.main(verbosity=2)
