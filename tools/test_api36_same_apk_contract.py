#!/usr/bin/env python3
"""Offline regressions for additive API36 same-APK receipt bindings."""
from __future__ import annotations

import copy
import importlib.util
import unittest
from pathlib import Path

MODULE_PATH=Path(__file__).with_name("api36_same_apk_contract_check.py")
SPEC=importlib.util.spec_from_file_location("api36_contract",MODULE_PATH)
assert SPEC and SPEC.loader
contract=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(contract)

P5SHA="a"*64
RUNTIME_SHA="b"*64
VISUAL_SHA="c"*64

class Api36ContractTests(unittest.TestCase):
    def valid(self)->dict:
        apk=contract.APK_SHA256
        return {
            "schemaVersion":1,
            "kind":"SOS_API36_SAME_APK_COMPATIBILITY_RECEIPT",
            "result":"PASS",
            "api36Pass":True,
            "sourceSha":contract.SOURCE_SHA,
            "apkSha256":apk,
            "p4ApkSha256":apk,
            "installedApkSha256":apk,
            "deviceClass":"EMULATOR",
            "roKernelQemu":"1",
            "androidSdk":36,
            "targetSdk":36,
            "p5Prerequisite":"PASS",
            "p5ReceiptSha256":P5SHA,
            "runtimeSha256":RUNTIME_SHA,
            "visualReviewSha256":VISUAL_SHA,
            "replacesCanonicalP5":False,
            "checks":{**contract.REQUIRED_CHECKS,"realSmsSent":False},
        }

    def assert_rejected(self,mutate,p5=P5SHA,runtime=RUNTIME_SHA,visual=VISUAL_SHA):
        receipt=copy.deepcopy(self.valid())
        mutate(receipt)
        with self.assertRaises(contract.ContractError):
            contract.validate_receipt(receipt,p5,runtime,visual)

    def test_accepts_exact_additive_api36_evidence(self):
        contract.validate_receipt(self.valid(),P5SHA,RUNTIME_SHA,VISUAL_SHA)

    def test_rejects_api35_masquerading_as_api36(self):
        self.assert_rejected(lambda r:r.__setitem__("androidSdk",35))

    def test_rejects_alternate_apk(self):
        self.assert_rejected(lambda r:r.__setitem__("installedApkSha256","d"*64))

    def test_rejects_missing_navigation_mode(self):
        self.assert_rejected(lambda r:r["checks"].pop("threeButtonNavigation"))

    def test_rejects_unbound_p5_receipt(self):
        with self.assertRaises(contract.ContractError):
            contract.validate_receipt(self.valid(),"d"*64,RUNTIME_SHA,VISUAL_SHA)

    def test_rejects_unbound_runtime(self):
        with self.assertRaises(contract.ContractError):
            contract.validate_receipt(self.valid(),P5SHA,"d"*64,VISUAL_SHA)

    def test_rejects_unbound_visual_review(self):
        with self.assertRaises(contract.ContractError):
            contract.validate_receipt(self.valid(),P5SHA,RUNTIME_SHA,"d"*64)

    def test_rejects_attempt_to_replace_canonical_p5(self):
        self.assert_rejected(lambda r:r.__setitem__("replacesCanonicalP5",True))

    def test_runtime_requires_exact_p5_binding(self):
        runtime={
            "schemaVersion":1,"kind":"SOS_API36_AUTOMATED_RUNTIME","result":"AUTOMATED_PASS",
            "sourceSha":contract.SOURCE_SHA,"apkSha256":contract.APK_SHA256,
            "installedApkSha256":contract.APK_SHA256,"p5ReceiptSha256":P5SHA,
            "deviceClass":"EMULATOR","roKernelQemu":"1","androidSdk":36,"targetSdk":36,
            "checks":{
                "installLaunch":"PASS","installedExactApk":"PASS","launcherOnlyNavigation":"PASS",
                "gestureNavigation":"PASS","threeButtonNavigation":"PASS",
                "predictiveBackRuntimeTransition":"PASS","largeFont200Observed":"PASS",
                "darkModeObserved":"PASS","fatalCrash":"ABSENT","anr":"ABSENT","realSmsSent":False,
            },
        }
        contract.validate_runtime(runtime,P5SHA)
        runtime["p5ReceiptSha256"]="d"*64
        with self.assertRaises(contract.ContractError):
            contract.validate_runtime(runtime,P5SHA)

    def test_contract_requires_local_p5_bundle_and_runtime_visual_files(self):
        source=MODULE_PATH.read_text(encoding="utf-8")
        self.assertIn('root/"p5-prerequisite"/"P5_RECEIPT.json"',source)
        self.assertIn('runtime_path=root/"API36_RUNTIME.json"',source)
        self.assertIn('review_path=root/"API36_VISUAL_REVIEW.json"',source)
        self.assertIn("visual evidence hash mismatch",source)

    def test_contract_has_no_environment_override_for_p5_validator(self):
        source=MODULE_PATH.read_text(encoding="utf-8")
        self.assertNotIn("environ",source)
        self.assertIn('repo/"ci"/"p5_receipt_contract_check.sh"',source)

if __name__=="__main__":
    unittest.main()
