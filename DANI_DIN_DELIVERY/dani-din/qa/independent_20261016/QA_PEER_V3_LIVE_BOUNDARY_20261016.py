"""Independent bounded READ-ONLY V101 V3 scope and LIVE integration gate.
No LIVE imports, database access, key access, subprocess spawn, or writes.
A failing LIVE gate means 'not integrated', not 'V3 cryptographic vulnerability'.
"""
from __future__ import annotations
import ast
import hashlib
import importlib.util
import json
import pathlib
import unittest

ROOT = pathlib.Path(r"C:\Users\micha\StudioShmidt\control\qa\receipt_authority_v2_independent_20261015_1151")
ENGINE = pathlib.Path(r"C:\Users\micha\AppData\Local\DaniDinV101\versions\101.0.7-cd9240e50e574f5dba131789dc627baa\danidin\orchestration.py")
TARGET = ROOT / "receipt_authority_v3_scope_candidate_20261016.py"
STAGING = ROOT / "native_receipt_engine_staging_20261016.py"
PINS = {
 TARGET: "92ec14016b5f413862af4b0441caa97c1b3c148dd637597c9862b3c74006841c",
 STAGING: "5965e45960b26e33228362e61846d1704c29d11fc10ce48562b2efb75e4e42d7",
 ENGINE: "3b8f5d20e111c5e40bc24126cd842b846de15400bfa6f07edd26f2b7e653aa67",
}
for file, pin in PINS.items():
    got = hashlib.sha256(file.read_bytes()).hexdigest()
    if got != pin:
        raise SystemExit("SOURCE_PIN_MISMATCH: " + file.name + " " + got)
print("QA_PEER_SOURCE_PINS_PASS:", *(p.name+"="+h for p,h in PINS.items()), flush=True)
spec = importlib.util.spec_from_file_location("qa_peer_v3_source", TARGET)
v3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v3)
source = ENGINE.read_text(encoding="utf-8")
tree = ast.parse(source)
framework = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "DetectiveFramework")
def method_source(name):
    node = next(n for n in framework.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name)
    return ast.get_source_segment(source, node) or ""
def receipt():
    return dict(version=3, protocol_version=v3.PROTOCOL_VERSION,
     issuer_id="canonical-engine", key_version="key-1", owner_approval_id="ap-1",
     task_id="task-1", subtask_id="subtask-1", mission_id="mission-1",
     job_id="job-1", device_id="laptop", holder="worker-1",
     fencing_token=8, idempotency_key="request-1", audit_event_id=19,
     audit_event_hash="a"*64, artifact_sha256="b"*64, result_sha256="c"*64,
     issued_at=1000, expires_at=1100, nonce="nonce-123456789000000")
def event(p):
    return {k:v for k,v in p.items() if k != "audit_event_hash"}

class ScopedPeerChecks(unittest.TestCase):
    def test_01_v3_valid_positive(self):
        p=receipt()
        self.assertTrue(v3._audit_payload_scope(json.dumps(event(p)),p))
    def test_02_other_fields_rejected(self):
        baseline=receipt()
        variants={
          "task_id":"task-foreign", "owner_approval_id":"ap-foreign",
          "holder":"worker-foreign", "idempotency_key":"different",
          "fencing_token":9, "audit_event_id":20, "nonce":"newnonce-1234567890",
          "key_version":"key-2", "issued_at":1001, "expires_at":1101,
        }
        for field, value in variants.items():
            with self.subTest(field=field):
                fake=event(baseline); fake[field]=value
                self.assertFalse(v3._audit_payload_scope(json.dumps(fake),baseline),field)
    def test_03_extra_field_or_missing_field_rejected(self):
        p=receipt(); a=event(p); a["injected"]="x"
        self.assertFalse(v3._audit_payload_scope(json.dumps(a),p))
        del a["injected"]; del a["task_id"]
        self.assertFalse(v3._audit_payload_scope(json.dumps(a),p))
    def test_04_duplicate_identity_key_rejected(self):
        p=receipt()
        raw=json.dumps(event(p))[:-1]+', "task_id":"task-1"}'
        self.assertFalse(v3._audit_payload_scope(raw,p))

class LiveIntegrationGates(unittest.TestCase):
    """Expected RED until actual existing engine uses signed receipt as authority."""
    def test_05_record_result_issues_native_signed_receipt(self):
        s=method_source("record_result")
        self.assertTrue("NativeReceiptAuthority" in s or "issue_after_native_action" in s,
          "RELEASE_BLOCKER: installed record_result persists SHA-256 telemetry, no native V3 signed issuer call")
    def test_06_verify_receipt_validates_native_signature(self):
        s=method_source("verify_receipt")
        self.assertTrue("NativeReceiptAuthority" in s or "verify_persisted_after_restart" in s
                        or "hmac.compare_digest" in s,
          "RELEASE_BLOCKER: installed receipt verification does not authenticate V3 issuer/signature")
    def test_07_complete_done_is_atomic_with_verified_signed_receipt(self):
        s=method_source("complete")
        self.assertFalse("self.record_result(" in s and "self.store.execute(" in s
                         and "UPDATE jobs SET status='DONE'" in s,
          "RELEASE_BLOCKER: installed COMPLETE writes receipt then updates DONE in a separate store call")

if __name__ == "__main__":
    unittest.main(verbosity=2)
