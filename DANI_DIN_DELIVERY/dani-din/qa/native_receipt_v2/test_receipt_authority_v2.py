"""Windows isolated V101 authority tests against a REAL source-review artifact.

No V101 LIVE DB, engine, service, browser, device, credentials, network or worker.
SQLite and the key exist only within temporary QA directories / process memory.
"""
from __future__ import annotations
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import secrets
import sqlite3
import tempfile
import unittest

from receipt_authority_v2 import (
    SCHEMA, ReceiptDenied, canonical, sha256,
    issue_after_native_action, consume_once, verify_persisted_after_restart
)

HERE=Path(__file__).resolve().parent
SOURCE_REPORT=HERE / "receipt_chain_static_QA.json"
# Fail closed if target evidence is unavailable rather than inventing real proof.
if not SOURCE_REPORT.is_file():
    SOURCE_REPORT=Path(r"C:\Users\micha\StudioShmidt\research\qa_receipt_consumer_gate_20261015\receipt_chain_static_QA.json")
assert SOURCE_REPORT.is_file(), "Readback of actual LIVE-source review required"
ORIGINAL=SOURCE_REPORT.read_bytes()
ORIGINAL_SHA=sha256(ORIGINAL)

class NativeV2Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="v101-receipt-v2-qa-")
        self.addCleanup(self.tmp.cleanup)
        self.db=Path(self.tmp.name)/"only_test.sqlite3"
        self.key=secrets.token_bytes(32)  # ephemeral QA only; never written to a file/log
        self.conn=self.connect()
        self.addCleanup(lambda: self.conn.close())
        self.conn.executescript("""
        CREATE TABLE approvals(id TEXT PRIMARY KEY, action_type TEXT,status TEXT,
                               expires_at INTEGER,preview_json TEXT);
        CREATE TABLE jobs(id TEXT PRIMARY KEY,mission_id TEXT,status TEXT);
        CREATE TABLE events(id INTEGER PRIMARY KEY,hash TEXT);
        CREATE TABLE sovereign_execution_bindings(
            mission_id TEXT PRIMARY KEY,approval_id TEXT,device_id TEXT,holder TEXT,
            fencing_token INTEGER,lease_expires INTEGER,idempotency_key TEXT,state TEXT
        );
        """)
        self.conn.execute(SCHEMA)
        self.conn.execute("INSERT INTO approvals VALUES(?,?,?, ?,?)",(
            "approval-scoped-1","sovereign.dispatch","EXECUTING",1700,
            json.dumps({"mission_id":"mission-source-review-1","device_id":"MICHAEL-LAPTOP",
                        "idempotency_key":"intake:source-review-1"})))
        self.conn.execute("INSERT INTO jobs VALUES(?,?,?)",(
            "job-source-review-1","mission-source-review-1","RUNNING"))
        self.conn.execute("INSERT INTO events VALUES(11,?)",("a"*64,))
        self.conn.execute("INSERT INTO sovereign_execution_bindings VALUES(?,?,?,?,?,?,?,?)",(
            "mission-source-review-1","approval-scoped-1","MICHAEL-LAPTOP",
            "existing-writer-test",7,1600,"intake:source-review-1","RUNNING"))
        self.result={"ok":True,"action":"real_existing_V101_source_audit_review",
                     "source_receipt_sha256":ORIGINAL_SHA}
        self.payload={
          "version":2, "key_version":"native_v2_test_only",
          "owner_approval_id":"approval-scoped-1",
          "mission_id":"mission-source-review-1","job_id":"job-source-review-1",
          "device_id":"MICHAEL-LAPTOP","holder":"existing-writer-test",
          "fencing_token":7,"idempotency_key":"intake:source-review-1",
          "audit_event_id":11,"audit_event_hash":"a"*64,
          "artifact_sha256":ORIGINAL_SHA,
          "result_sha256":sha256(canonical(self.result)),
          "issued_at":1500,"expires_at":1550,"nonce":"qa-only-unique-nonce-12345"
        }
    def connect(self):
        c=sqlite3.connect(self.db,timeout=.15,isolation_level=None)
        c.row_factory=sqlite3.Row
        return c
    def start(self):
        self.conn.execute("BEGIN IMMEDIATE")
    def issue(self,**kw):
        return issue_after_native_action(self.conn,self.payload,secret=kw.get("secret",self.key),
                    result=kw.get("result",self.result),
                    artifact_sha256=kw.get("artifact_sha",ORIGINAL_SHA),
                    now=kw.get("now",1500),stop_reader=kw.get("stop",lambda:False))
    def consume(self,receipt,**kw):
        return consume_once(self.conn,receipt,secret=kw.get("secret",self.key),
                    expected_result=kw.get("result",self.result),
                    trusted_artifact_sha=kw.get("artifact_sha",ORIGINAL_SHA),
                    now=kw.get("now",1500),stop_reader=kw.get("stop",lambda:False))
    def test_01_real_source_artifact_sign_consume_restart_verify(self):
        self.start()
        signed=self.issue()
        accepted=self.consume(signed)
        self.assertTrue(accepted["verified"])
        self.conn.execute("UPDATE jobs SET status='DONE' WHERE id=?",(self.payload["job_id"],))
        self.conn.execute("UPDATE sovereign_execution_bindings SET state='DONE' WHERE mission_id=?",(self.payload["mission_id"],))
        self.conn.execute("UPDATE approvals SET status='EXECUTED' WHERE id=?",(self.payload["owner_approval_id"],))
        self.conn.commit()
        self.conn.close()
        self.conn=self.connect()
        self.assertTrue(verify_persisted_after_restart(self.conn,signed,secret=self.key,
                    expected_result=self.result,trusted_artifact_sha=sha256(SOURCE_REPORT.read_bytes())))
        self.assertFalse(verify_persisted_after_restart(self.conn,signed,secret=self.key,
                    expected_result=self.result,trusted_artifact_sha="b"*64))
        self.assertEqual(self.conn.execute("SELECT count(*) FROM native_receipts_v2_consumed").fetchone()[0],1)
    def test_02_legacy_sha_recalculation_cannot_replace_hmac(self):
        self.start()
        signed=self.issue()
        signed["signature"]=hashlib.sha256(canonical(self.payload)).hexdigest()
        with self.assertRaisesRegex(ReceiptDenied,"Unsigned|forged"):
            self.consume(signed)
    def test_03_mutation_of_every_signed_identity_rejected(self):
        self.start()
        signed=self.issue()
        mutations={
          "owner_approval_id":"approval-attacker",
          "mission_id":"mission-other",
          "job_id":"job-other",
          "device_id":"protected-desktop",
          "holder":"other-writer",
          "fencing_token":8,
          "idempotency_key":"intake:other",
          "audit_event_id":12,
          "audit_event_hash":"b"*64,
          "artifact_sha256":"b"*64,
          "result_sha256":"b"*64,
          "issued_at":1499,
          "expires_at":1560,
          "nonce":"new-valid-nonce-1234567",
          "key_version":"v3",
        }
        for field,new in mutations.items():
            with self.subTest(field=field):
                changed={"payload":{**signed["payload"],field:new},"signature":signed["signature"]}
                with self.assertRaises(ReceiptDenied):
                    self.consume(changed)
        self.assertEqual(self.conn.execute("SELECT count(*) FROM native_receipts_v2_consumed").fetchone()[0],0)
    def test_04_wrong_key_denied(self):
        self.start()
        signed=self.issue()
        with self.assertRaisesRegex(ReceiptDenied,"Unsigned|forged"):
            self.consume(signed,secret=secrets.token_bytes(32))
    def test_05_missing_signer_key_fails_closed(self):
        self.start()
        with self.assertRaisesRegex(ReceiptDenied,"key unavailable"):
            self.issue(secret=b"")
    def test_06_missing_or_unknown_owner_stop_denied(self):
        self.start()
        for state in [True,None]:
            with self.subTest(state=state):
                with self.assertRaisesRegex(ReceiptDenied,"STOP"):
                    self.issue(stop=lambda v=state:v)
        with self.assertRaisesRegex(ReceiptDenied,"STOP"):
            self.issue(stop=None)
    def test_07_revoked_approval_denied(self):
        self.conn.execute("UPDATE approvals SET status='REJECTED'")
        self.start()
        with self.assertRaisesRegex(ReceiptDenied,"approval"):
            self.issue()
    def test_08_stale_fencing_token_denied(self):
        self.conn.execute("UPDATE sovereign_execution_bindings SET fencing_token=8")
        self.start()
        with self.assertRaisesRegex(ReceiptDenied,"fence"):
            self.issue()
    def test_09_owner_scope_device_mismatch_denied(self):
        self.conn.execute("UPDATE approvals SET preview_json=?",
                          (json.dumps({"mission_id":self.payload["mission_id"],
                                      "device_id":"protected-desktop",
                                      "idempotency_key":self.payload["idempotency_key"]}),))
        self.start()
        with self.assertRaisesRegex(ReceiptDenied,"scope"):
            self.issue()
    def test_10_expired_approval_denied(self):
        self.conn.execute("UPDATE approvals SET expires_at=1500")
        self.start()
        with self.assertRaisesRegex(ReceiptDenied,"approval"):
            self.issue()
    def test_11_expired_receipt_denied(self):
        self.start()
        with self.assertRaisesRegex(ReceiptDenied,"validity"):
            self.issue(now=1550)
    def test_12_real_artifact_hash_change_denied(self):
        self.start()
        with self.assertRaisesRegex(ReceiptDenied,"digest"):
            self.issue(artifact_sha="b"*64)
        signed=self.issue()
        with self.assertRaisesRegex(ReceiptDenied,"artifact"):
            self.consume(signed,artifact_sha="c"*64)
    def test_13_result_tampering_denied(self):
        self.start()
        signed=self.issue()
        with self.assertRaisesRegex(ReceiptDenied,"result"):
            self.consume(signed,result={"ok":False})
    def test_14_no_transaction_denied(self):
        with self.assertRaisesRegex(ReceiptDenied,"transaction"):
            self.issue()
    def test_15_second_writer_fails_immediate_sqlite_lock(self):
        self.start()
        another=self.connect()
        try:
            with self.assertRaises(sqlite3.OperationalError):
                another.execute("BEGIN IMMEDIATE")
        finally:
            another.close()
    def test_16_durable_nonce_and_job_replay_denied(self):
        self.start()
        signed=self.issue()
        self.consume(signed)
        self.conn.commit()
        self.start()
        with self.assertRaisesRegex(ReceiptDenied,"Duplicate"):
            self.consume(signed)
        self.conn.rollback()
    def test_17_unsigned_legacy_proof_denied_after_restart(self):
        self.start()
        signed=self.issue()
        self.consume(signed)
        self.conn.commit()
        unkeyed={"payload":signed["payload"],
                 "signature":hashlib.sha256(canonical(signed["payload"])).hexdigest()}
        self.assertFalse(verify_persisted_after_restart(self.conn,unkeyed,
                    secret=self.key,expected_result=self.result,trusted_artifact_sha=ORIGINAL_SHA))
    def test_18_invalid_schema_or_bool_fence_denied(self):
        self.start()
        cases=({**self.payload,"fencing_token":True},{**self.payload,"extra":"x"},
               {**self.payload,"key_version":""},{**self.payload,"version":1})
        for p in cases:
            with self.subTest(candidate=p):
                with self.assertRaises(ReceiptDenied):
                    issue_after_native_action(self.conn,p,secret=self.key,result=self.result,
                                              artifact_sha256=ORIGINAL_SHA,now=1500,stop_reader=lambda:False)

    def _verified_recovery(self, signed):
        return verify_persisted_after_restart(
            self.conn, signed, secret=self.key,
            expected_result=self.result, trusted_artifact_sha=ORIGINAL_SHA)

    def test_19_nonterminal_job_never_verified(self):
        self.start()
        signed=self.issue()
        self.consume(signed)
        self.conn.commit()
        # A valid durable signed receipt is NOT proof of job DONE.
        self.assertFalse(self._verified_recovery(signed))
        self.conn.execute("UPDATE jobs SET status='DONE'")
        self.assertFalse(self._verified_recovery(signed))
        self.conn.execute("UPDATE sovereign_execution_bindings SET state='DONE'")
        self.assertFalse(self._verified_recovery(signed))
        self.conn.execute("UPDATE approvals SET status='EXECUTED'")
        self.assertTrue(self._verified_recovery(signed))

    def test_20_reopened_job_denied_after_prior_completion(self):
        self.start()
        signed=self.issue()
        self.consume(signed)
        self.conn.execute("UPDATE jobs SET status='DONE'")
        self.conn.execute("UPDATE sovereign_execution_bindings SET state='DONE'")
        self.conn.execute("UPDATE approvals SET status='EXECUTED'")
        self.conn.commit()
        self.assertTrue(self._verified_recovery(signed))
        self.conn.execute("UPDATE jobs SET status='RUNNING'")
        self.assertFalse(self._verified_recovery(signed))
        self.conn.execute("UPDATE jobs SET status='DONE'")
        self.assertTrue(self._verified_recovery(signed))
        self.conn.execute("UPDATE sovereign_execution_bindings SET state='RUNNING'")
        self.assertFalse(self._verified_recovery(signed))

    def test_21_postcommit_claim_context_drift_denied(self):
        self.start()
        signed=self.issue()
        self.consume(signed)
        self.conn.execute("UPDATE jobs SET status='DONE'")
        self.conn.execute("UPDATE sovereign_execution_bindings SET state='DONE'")
        self.conn.execute("UPDATE approvals SET status='EXECUTED'")
        self.conn.commit()
        self.assertTrue(self._verified_recovery(signed))
        mutations={"device_id":"protected-desktop","holder":"other-writer",
                   "fencing_token":8,"idempotency_key":"intake:other"}
        for column,bad in mutations.items():
            before=self.conn.execute(
                "SELECT "+column+" FROM sovereign_execution_bindings"
            ).fetchone()[0]
            self.conn.execute(
                "UPDATE sovereign_execution_bindings SET "+column+"=?",(bad,))
            with self.subTest(field=column):
                self.assertFalse(self._verified_recovery(signed))
            self.conn.execute(
                "UPDATE sovereign_execution_bindings SET "+column+"=?",(before,))
            self.assertTrue(self._verified_recovery(signed))

    def test_22_postcommit_approval_revocation_denied(self):
        self.start()
        signed=self.issue()
        self.consume(signed)
        self.conn.execute("UPDATE jobs SET status='DONE'")
        self.conn.execute("UPDATE sovereign_execution_bindings SET state='DONE'")
        self.conn.execute("UPDATE approvals SET status='EXECUTED'")
        self.conn.commit()
        self.assertTrue(self._verified_recovery(signed))
        self.conn.execute("UPDATE approvals SET status='REJECTED'")
        self.assertFalse(self._verified_recovery(signed))

def run():
    start_hash=sha256(Path(__file__).read_bytes())
    module_hash=sha256((HERE/"receipt_authority_v2.py").read_bytes())
    evidence_hash=sha256(SOURCE_REPORT.read_bytes())
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(NativeV2Tests)
    ids=[item.id() for item in suite]
    runner=unittest.TextTestRunner(verbosity=1)
    result=runner.run(suite)
    pass_all=(result.wasSuccessful() and not result.skipped
              and result.testsRun==len(ids)==len(set(ids))
              and start_hash==sha256(Path(__file__).read_bytes())
              and module_hash==sha256((HERE/"receipt_authority_v2.py").read_bytes())
              and evidence_hash==sha256(SOURCE_REPORT.read_bytes()))
    receipt={
      "event":"V101_RECEIPT_V2_NATIVE_WINDOWS_QA_20261015",
      "scope":"ISOLATED_NATIVE_QA_NOT_INSTALLED_IN_LIVE",
      "time_utc":datetime.now(timezone.utc).isoformat(),
      "tests_run":result.testsRun,"tests_unique":len(set(ids)),
      "failures":len(result.failures),"errors":len(result.errors),"skipped":len(result.skipped),
      "script_sha256":start_hash,"module_sha256":module_hash,
      "actual_preexisting_V101_source_review_artifact_sha256":evidence_hash,
      "test_cases":ids,
      "source_unmodified_during_test":True,
      "qa_pass":pass_all,
      "secret_source":"EPHEMERAL_QA_ONLY_NEVER_PERSISTED",
      "db_scope":"TemporaryDirectory only, not LIVE",
      "live_runtime_modified":False,"production_signer_integrated":False,
      "authorized_owner_session_verified":False,"real_worker_ack":False,
      "recovery_readback_simulated_with_new_SQLite_connection":True,
      "live_worker_recovery_verified":False,
    }
    target=HERE/"receipt_v2_native_QA_result.json"
    target.write_text(json.dumps(receipt,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    assert json.loads(target.read_text(encoding="utf-8"))==receipt
    print("RECEIPT_V2_QA",json.dumps({
       "pass":pass_all,"unique":len(set(ids)),"runs":result.testsRun,
       "errors":len(result.errors),"failures":len(result.failures),
       "module_sha256":module_hash,"receipt_sha256":sha256(target.read_bytes()),
       "source_artifact_sha256":evidence_hash
    },sort_keys=True))
    return 0 if pass_all else 1

if __name__=="__main__":
    raise SystemExit(run())
