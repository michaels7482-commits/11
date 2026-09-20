#!/usr/bin/env python3
"""Offline regression tests for P5 canonical-input and visual-evidence contracts."""
from __future__ import annotations
import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE=Path(__file__).resolve().parent
INPUT=HERE/"p5_input_contract_check.py"
TEMPLATE=HERE/"p5_make_visual_review_template.py"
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
    def make_input(self, root: Path):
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

    def make_p5(self, root: Path):
        receipt={
            "schemaVersion":1,"kind":"SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT",
            "result":"PASS","p5Pass":True,"sourceSha":SOURCE,
            "apkSha256":APK_SHA,"p4ApkSha256":APK_SHA,"installedApkSha256":APK_SHA,
            "deviceClass":"EMULATOR","p6Eligible":True,
            "checks":{
                "installLaunch":"PASS","installedExactApk":"PASS",
                "privateTargetPersistence":"PASS","redInAppTarget":"PASS",
                "permissionDeniedSafeFallback":"PASS","permissionDeniedFallbackActivity":"PASS",
                "permissionDeniedFallbackExactTargetMessage":"PASS",
                "accessibilityLargeDark":"PASS","unexpectedSensitivePermissions":"ABSENT",
                "fatalCrash":"ABSENT","realSmsSent":False,
            },
        }
        (root/"P5_RECEIPT.json").write_text(json.dumps(receipt),encoding="utf-8")
        hashes={}
        for i,name in enumerate(VISUAL):
            p=root/name; p.write_bytes((name+str(i)).encode())
            hashes[name]=hashlib.sha256(p.read_bytes()).hexdigest()
        review={
            "schemaVersion":1,"kind":"SOS_P5_VISUAL_REVIEW","result":"PASS",
            "sourceSha":SOURCE,"apkSha256":APK_SHA,"visualEvidence":hashes,
            "criteria":{key:True for key in CRITERIA},
        }
        (root/"P5_VISUAL_REVIEW.json").write_text(json.dumps(review),encoding="utf-8")

    def run_contract(self, root: Path):
        return subprocess.run(["bash",str(CONTRACT),str(root/"P5_RECEIPT.json")],
                              capture_output=True,text=True)

    def test_input_contract_accepts_exact_canonical_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); apk=self.make_input(root)
            p=subprocess.run(["python3",str(INPUT),str(root/"state.json"),str(root/"p4.json"),str(apk)],
                             capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stderr)

    def test_input_contract_rejects_receipt_hash_not_in_current_rc(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); apk=self.make_input(root)
            x=json.loads((root/"p4.json").read_text())
            x["apk"]["sha256"]="b"*64
            (root/"p4.json").write_text(json.dumps(x))
            p=subprocess.run(["python3",str(INPUT),str(root/"state.json"),str(root/"p4.json"),str(apk)],
                             capture_output=True,text=True)
            self.assertNotEqual(p.returncode,0)

    def test_visual_template_is_pending_and_hash_bound(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.make_p5(root)
            (root/"P5_VISUAL_REVIEW.json").unlink()
            p=subprocess.run(["python3",str(TEMPLATE),str(root)],
                             capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stderr)
            review=json.loads((root/"P5_VISUAL_REVIEW.json").read_text())
            self.assertEqual(review["result"],"REVIEW_REQUIRED")
            self.assertTrue(all(value is False for value in review["criteria"].values()))
            for name in VISUAL:
                self.assertEqual(review["visualEvidence"][name],hashlib.sha256((root/name).read_bytes()).hexdigest())

    def test_receipt_contract_accepts_hash_bound_visual_review(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.make_p5(root)
            p=self.run_contract(root)
            self.assertEqual(p.returncode,0,p.stderr)
            self.assertIn("visual_review_sha256=",p.stdout)

    def test_receipt_contract_rejects_missing_visual_review(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.make_p5(root)
            (root/"P5_VISUAL_REVIEW.json").unlink()
            p=self.run_contract(root)
            self.assertNotEqual(p.returncode,0)
            self.assertIn("visual acceptance pending",p.stderr)

    def test_receipt_contract_rejects_false_visual_criterion(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.make_p5(root)
            r=json.loads((root/"P5_VISUAL_REVIEW.json").read_text())
            r["criteria"]["noTextClipping"]=False
            (root/"P5_VISUAL_REVIEW.json").write_text(json.dumps(r))
            p=self.run_contract(root)
            self.assertNotEqual(p.returncode,0)
            self.assertIn("noTextClipping",p.stderr)

    def test_receipt_contract_rejects_tampered_visual_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.make_p5(root)
            (root/"p5-final.png").write_bytes(b"tampered")
            p=self.run_contract(root)
            self.assertNotEqual(p.returncode,0)
            self.assertIn("hash mismatch",p.stderr)

if __name__=="__main__":
    unittest.main(verbosity=2)
