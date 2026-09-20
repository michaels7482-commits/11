#!/usr/bin/env python3
"""Offline regressions for the additive API 36 same-APK receipt contract."""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).with_name("api36_same_apk_contract_check.py")
SPEC = importlib.util.spec_from_file_location("api36_contract", MODULE_PATH)
assert SPEC and SPEC.loader
contract = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(contract)


class Api36ContractTests(unittest.TestCase):
    def valid(self) -> dict:
        apk = contract.APK_SHA256
        return {
            "schemaVersion": 1,
            "kind": "SOS_API36_SAME_APK_COMPATIBILITY_RECEIPT",
            "result": "PASS",
            "api36Pass": True,
            "sourceSha": contract.SOURCE_SHA,
            "apkSha256": apk,
            "p4ApkSha256": apk,
            "installedApkSha256": apk,
            "deviceClass": "EMULATOR",
            "roKernelQemu": "1",
            "androidSdk": 36,
            "targetSdk": 36,
            "p5Prerequisite": "PASS",
            "p5ReceiptSha256": "a" * 64,
            "replacesCanonicalP5": False,
            "checks": {**contract.REQUIRED_CHECKS, "realSmsSent": False},
        }

    def assert_rejected(self, mutate) -> None:
        receipt = copy.deepcopy(self.valid())
        mutate(receipt)
        with self.assertRaises(contract.ContractError):
            contract.validate_receipt(receipt, "a" * 64)

    def test_accepts_exact_additive_api36_evidence(self):
        contract.validate_receipt(self.valid(), "a" * 64)

    def test_rejects_api35_masquerading_as_api36(self):
        self.assert_rejected(lambda r: r.__setitem__("androidSdk", 35))

    def test_rejects_alternate_apk(self):
        self.assert_rejected(lambda r: r.__setitem__("installedApkSha256", "b" * 64))

    def test_rejects_missing_navigation_mode(self):
        self.assert_rejected(lambda r: r["checks"].pop("threeButtonNavigation"))

    def test_rejects_unbound_p5_receipt(self):
        with self.assertRaises(contract.ContractError):
            contract.validate_receipt(self.valid(), "b" * 64)

    def test_rejects_attempt_to_replace_canonical_p5(self):
        self.assert_rejected(lambda r: r.__setitem__("replacesCanonicalP5", True))

    def test_contract_has_no_environment_override_for_p5_validator(self):
        source = MODULE_PATH.read_text(encoding="utf-8")
        self.assertNotIn("environ", source)
        self.assertIn('root / "ci" / "p5_receipt_contract_check.sh"', source)


if __name__ == "__main__":
    unittest.main()
