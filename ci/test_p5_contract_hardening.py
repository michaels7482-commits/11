#!/usr/bin/env python3
"""Offline regression tests for P5 canonical-input and visual-evidence contracts."""
from __future__ import annotations
import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE=Path(__file__).resolve().parent
INPUT=HERE/"p5_input_contract_check.py"
TEMPLATE=HERE/"p5_make_visual_review_template.py"
CONTRACT=HERE/"p5_receipt_contract_check.sh"
HARNESS=HERE/"p5_emulator_from_p4.sh"
SOURCE="af6f71cc14e8721022f0e1aa442d11b9b4d52223"
CANONICAL_APK_SHA="c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"
APK_BYTES=b"canonical-p5-test-fixture"
APK_SHA=hashlib.sha256(APK_BYTES).hexdigest()
VISUAL=("p5-final.png","p5-final.xml","p5-fallback.png","p5-fallback.xml","P5_VISUAL_STATE.txt")
CRITERIA=(
    "noTextClipping","noTextOverlap","noHiddenPrimaryActions",
    "trafficLightButtonsVisible","rtlHebrewReadable","darkModeUsable",
    "fallbackComposerReadable",
)

class P5ContractHardening(unittest.TestCase):
    def run_harness_boundary(self, state_hash=None, receipt_hash=None):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            (root/"docs").mkdir()
            (root/"bin").mkdir()
            evidence=root/"evidence"
            evidence.mkdir()
            payload=b"offline APK fixture, not an Android binary"
            digest=hashlib.sha256(payload).hexdigest()
            (evidence/"test.apk").write_bytes(payload)
            state={"currentRc":{"sha":SOURCE,"apkSha256":digest if state_hash is None else state_hash}}
            receipt={
                "result":"PASS","kind":"SOS_P4_INDEPENDENT_EVIDENCE_RECEIPT",
                "promotionEligible":True,"independentRetrievalVerified":True,
                "sourceSha":SOURCE,
                "apk":{"file":"test.apk","sha256":digest if receipt_hash is None else receipt_hash},
            }
            (root/"docs/SOS_RC_STATE.json").write_text(json.dumps(state),encoding="utf-8")
            (evidence/"P4_INDEPENDENT_RECEIPT.json").write_text(json.dumps(receipt),encoding="utf-8")
            adb=root/"bin/adb"
            adb.write_text("#!/bin/sh\necho ADB_BOUNDARY_REACHED >&2\nexit 77\n",encoding="utf-8")
            adb.chmod(0o755)
            env=dict(os.environ,PATH=str(root/"bin")+os.pathsep+os.environ["PATH"])
            return subprocess.run(
                ["bash",str(HARNESS),str(evidence),str(root/"out")],
                cwd=root,env=env,capture_output=True,text=True,
            )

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
            "apkSha256":CANONICAL_APK_SHA,"p4ApkSha256":CANONICAL_APK_SHA,
            "installedApkSha256":CANONICAL_APK_SHA,
            "deviceClass":"EMULATOR","roKernelQemu":"1","androidSdk":35,
            "fontScaleObserved":2.0,"nightModeObserved":"Night mode: yes",
            "p6Eligible":True,
            "checks":{
                "installLaunch":"PASS","installedExactApk":"PASS",
                "privateTargetPersistence":"PASS","redInAppTarget":"PASS",
                "permissionDeniedSafeFallback":"PASS","permissionDeniedFallbackActivity":"PASS",
                "permissionDeniedFallbackExactTargetMessage":"PASS",
                "accessibilityLargeDark":"PASS","unexpectedSensitivePermissions":"ABSENT",
                "fatalCrash":"ABSENT","anr":"ABSENT","realSmsSent":False,
            },
        }
        (root/"P5_RECEIPT.json").write_text(json.dumps(receipt),encoding="utf-8")
        hashes={}
        for i,name in enumerate(VISUAL):
            p=root/name; p.write_bytes((name+str(i)).encode())
            hashes[name]=hashlib.sha256(p.read_bytes()).hexdigest()
        review={
            "schemaVersion":1,"kind":"SOS_P5_VISUAL_REVIEW","result":"PASS",
            "sourceSha":SOURCE,"apkSha256":CANONICAL_APK_SHA,"visualEvidence":hashes,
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

    def test_harness_matching_identity_reaches_device_boundary(self):
        p=self.run_harness_boundary()
        self.assertEqual(p.returncode,77,p.stderr)
        self.assertIn("ADB_BOUNDARY_REACHED",p.stderr)

    def test_harness_rejects_receipt_hash_not_in_current_rc_before_adb(self):
        p=self.run_harness_boundary(receipt_hash="b"*64)
        self.assertEqual(p.returncode,2,p.stderr)
        self.assertIn("receipt APK SHA256 does not match current RC",p.stderr)
        self.assertNotIn("ADB_BOUNDARY_REACHED",p.stderr)

    def test_harness_rejects_invalid_current_rc_hash_before_adb(self):
        for value in ("","not-a-hash",123):
            with self.subTest(value=value):
                p=self.run_harness_boundary(state_hash=value)
                self.assertEqual(p.returncode,2,p.stderr)
                self.assertIn("current RC APK SHA256 missing/invalid",p.stderr)
                self.assertNotIn("ADB_BOUNDARY_REACHED",p.stderr)

    def test_harness_rejects_complete_forbidden_permission_surface(self):
        script=HARNESS.read_text(encoding="utf-8")
        start=script.index("! grep -q 'android.permission.READ_CONTACTS'")
        end=script.index("if grep -E 'FATAL EXCEPTION",start)
        audit=script[start:end]
        forbidden=(
            "READ_CONTACTS","READ_SMS","RECEIVE_SMS","CALL_PHONE",
            "ACCESS_FINE_LOCATION","INTERNET","ACCESS_COARSE_LOCATION",
            "ACCESS_BACKGROUND_LOCATION","RECORD_AUDIO","POST_NOTIFICATIONS",
        )
        with tempfile.TemporaryDirectory() as folder:
            package=Path(folder)/"package.txt"
            for permission in (None,)+forbidden:
                with self.subTest(permission=permission):
                    package.write_text(
                        "android.permission.SEND_SMS\n"+
                        (f"android.permission.{permission}\n" if permission else ""),
                        encoding="utf-8",
                    )
                    p=subprocess.run(
                        ["bash","-c","set -euo pipefail\nfail() { exit 2; }\n"+audit],
                        env=dict(os.environ,OUT=folder),capture_output=True,text=True,
                    )
                    self.assertEqual(p.returncode,0 if permission is None else 2,p.stderr)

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

    def test_receipt_contract_rejects_self_consistent_noncanonical_source(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.make_p5(root)
            receipt=json.loads((root/"P5_RECEIPT.json").read_text())
            review=json.loads((root/"P5_VISUAL_REVIEW.json").read_text())
            receipt["sourceSha"]="b"*40
            review["sourceSha"]="b"*40
            (root/"P5_RECEIPT.json").write_text(json.dumps(receipt))
            (root/"P5_VISUAL_REVIEW.json").write_text(json.dumps(review))
            p=self.run_contract(root)
            self.assertNotEqual(p.returncode,0)
            self.assertIn("frozen canonical RC",p.stderr)

    def test_receipt_contract_rejects_self_consistent_noncanonical_apk(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.make_p5(root)
            receipt=json.loads((root/"P5_RECEIPT.json").read_text())
            review=json.loads((root/"P5_VISUAL_REVIEW.json").read_text())
            alternate="b"*64
            receipt["apkSha256"]=alternate
            receipt["p4ApkSha256"]=alternate
            receipt["installedApkSha256"]=alternate
            review["apkSha256"]=alternate
            (root/"P5_RECEIPT.json").write_text(json.dumps(receipt))
            (root/"P5_VISUAL_REVIEW.json").write_text(json.dumps(review))
            p=self.run_contract(root)
            self.assertNotEqual(p.returncode,0)
            self.assertIn("exact promoted canonical APK",p.stderr)

    def test_receipt_contract_rejects_non_qemu_device(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.make_p5(root)
            receipt=json.loads((root/"P5_RECEIPT.json").read_text())
            receipt["roKernelQemu"]="0"
            (root/"P5_RECEIPT.json").write_text(json.dumps(receipt))
            p=self.run_contract(root)
            self.assertNotEqual(p.returncode,0)
            self.assertIn("roKernelQemu != 1",p.stderr)

    def test_receipt_contract_rejects_wrong_android_sdk(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.make_p5(root)
            receipt=json.loads((root/"P5_RECEIPT.json").read_text())
            receipt["androidSdk"]=34
            (root/"P5_RECEIPT.json").write_text(json.dumps(receipt))
            p=self.run_contract(root)
            self.assertNotEqual(p.returncode,0)
            self.assertIn("androidSdk != 35",p.stderr)

    def test_receipt_contract_rejects_wrong_font_scale(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.make_p5(root)
            receipt=json.loads((root/"P5_RECEIPT.json").read_text())
            receipt["fontScaleObserved"]=1.0
            (root/"P5_RECEIPT.json").write_text(json.dumps(receipt))
            p=self.run_contract(root)
            self.assertNotEqual(p.returncode,0)
            self.assertIn("fontScaleObserved != 2.0",p.stderr)

    def test_receipt_contract_rejects_wrong_night_mode(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.make_p5(root)
            receipt=json.loads((root/"P5_RECEIPT.json").read_text())
            receipt["nightModeObserved"]="Night mode: no"
            (root/"P5_RECEIPT.json").write_text(json.dumps(receipt))
            p=self.run_contract(root)
            self.assertNotEqual(p.returncode,0)
            self.assertIn("nightModeObserved != yes",p.stderr)


    def test_receipt_contract_rejects_missing_anr_proof(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.make_p5(root)
            receipt=json.loads((root/"P5_RECEIPT.json").read_text())
            del receipt["checks"]["anr"]
            (root/"P5_RECEIPT.json").write_text(json.dumps(receipt))
            p=self.run_contract(root)
            self.assertNotEqual(p.returncode,0)
            self.assertIn("checks.anr != ABSENT",p.stderr)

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
