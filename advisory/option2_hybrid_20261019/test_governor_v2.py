import hashlib
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

from governor_v2 import GateError, Governor


def hash_string(s):
    return hashlib.sha256(s.encode()).hexdigest()


class GovernedTransferTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.clock = [1000.0]
        self.g = Governor(self.base / "candidate.sqlite", clock=lambda: self.clock[0])
        self.primary_evidence = hash_string("independent primary preflight")
        self.fallback_evidence = hash_string("independent fallback preflight")
        self.qa_evidence = hash_string("QA readback with SHA and stop recovery")
        self.owner_gate = hash_string("owner policy verified authorized zero-spend")
        self.recipient = hash_string("recipient QA acknowledgment")
        self.g.register("codex-primary", "codex-app-server", "existing_entitlement", verified=True, evidence_sha=self.primary_evidence)
        self.g.register("ollama-fallback", "local-ollama", "local_free", verified=True, evidence_sha=self.fallback_evidence)
        self.g.create_task("ENGINE-101")
        self.artifact = self.base / "staged-output.txt"
        self.artifact.write_bytes(b"artifact-v1: safe isolated test\n")
        self.lease = self.g.start("ENGINE-101", "codex-primary")

    def tearDown(self):
        self.g.close()
        self.tmp.cleanup()

    def _pause_ready(self, signal="credit_exhausted"):
        self.g.checkpoint("ENGINE-101", "codex-primary", self.lease["fence"], self.artifact)
        self.g.fail("ENGINE-101", "codex-primary", self.lease["fence"], signal)
        return self.g.prepare_standby("ENGINE-101", "ollama-fallback", self.artifact, self.qa_evidence)

    def test_real_failover_old_writer_fenced(self):
        ready = self._pause_ready()
        self.assertEqual(ready["state"], "STANDBY_READY_NOT_RUNNING")
        self.assertIsNone(self.g.status("ENGINE-101")["active_builder"])
        with self.assertRaises(GateError):
            self.g.checkpoint("ENGINE-101", "codex-primary", self.lease["fence"], self.artifact)
        promoted = self.g.promote("ENGINE-101", "ollama-fallback", owner_policy_receipt_sha=self.owner_gate, qa_receipt_sha=self.qa_evidence)
        self.assertEqual(promoted["fence"], 3)
        with self.assertRaises(GateError):
            self.g.heartbeat("ENGINE-101", "codex-primary", self.lease["fence"])
        self.assertEqual(self.g.verify_journal()["chain"], "PASS")

    def test_rate_limit_auto_fences_without_handoff(self):
        self.g.checkpoint("ENGINE-101", "codex-primary", 1, self.artifact)
        result = self.g.fail("ENGINE-101", "codex-primary", 1, "rate_limit")
        self.assertEqual(result["state"], "HOLD_FOR_QA")
        self.assertIsNone(self.g.status("ENGINE-101")["active_builder"])
        with self.assertRaises(GateError):
            self.g.promote("ENGINE-101", "ollama-fallback", owner_policy_receipt_sha=self.owner_gate, qa_receipt_sha=self.qa_evidence)

    def test_idempotent_canonical_task(self):
        self.assertFalse(self.g.create_task("ENGINE-101"))
        self.assertEqual(self.g.db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0], 1)
        with self.assertRaises(GateError):
            self.g.start("ENGINE-101", "ollama-fallback")

    def test_no_new_paid_adapters(self):
        with self.assertRaises(GateError):
            self.g.register("vendor-paid", "cloud-api", "paid", verified=True, evidence_sha=hash_string("x"))
        with self.assertRaises(GateError):
            self.g.register("unverified", "shell", "local_free", verified=True, evidence_sha="")

    def test_wrong_checkpoint_sha_refused(self):
        self.g.checkpoint("ENGINE-101", "codex-primary", 1, self.artifact)
        self.g.fail("ENGINE-101", "codex-primary", 1, "worker_crash")
        changed = self.base / "other.bin"; changed.write_bytes(b"tampered")
        with self.assertRaises(GateError):
            self.g.prepare_standby("ENGINE-101", "ollama-fallback", changed, self.qa_evidence)
        self.assertIsNone(self.g.status("ENGINE-101")["standby_builder"])

    def test_expired_lease_fails_closed(self):
        self.clock[0] += 61
        with self.assertRaises(GateError):
            self.g.checkpoint("ENGINE-101", "codex-primary", 1, self.artifact)
        self.assertEqual(self.g.status("ENGINE-101")["state"], "RUNNING")
        # Expiry alone cannot grant rights to another writer.
        with self.assertRaises(GateError):
            self.g.start("ENGINE-101", "ollama-fallback")

    def test_no_unapproved_promotion(self):
        self._pause_ready()
        for policy, qa in [('', self.qa_evidence), (self.owner_gate, ''), (self.qa_evidence, self.qa_evidence), (self.owner_gate, hash_string('other'))]:
            with self.assertRaises(GateError):
                self.g.promote("ENGINE-101", "ollama-fallback", owner_policy_receipt_sha=policy, qa_receipt_sha=qa)
        self.assertEqual(self.g.status("ENGINE-101")["state"], "HOLD_FOR_QA")

    def test_journal_tamper_detected(self):
        self.assertEqual(self.g.verify_journal()["chain"], "PASS")
        self.g.db.execute("UPDATE journal SET payload='{}' WHERE seq=1")
        with self.assertRaises(GateError): self.g.verify_journal()

    def test_full_verified_completion(self):
        self._pause_ready()
        lease = self.g.promote("ENGINE-101", "ollama-fallback", owner_policy_receipt_sha=self.owner_gate, qa_receipt_sha=self.qa_evidence)
        self.g.checkpoint("ENGINE-101", "ollama-fallback", lease["fence"], self.artifact)
        r = self.g.complete("ENGINE-101", "ollama-fallback", lease["fence"], self.artifact, self.recipient)
        self.assertEqual(r["state"], "DONE_VERIFIED")
        with self.assertRaises(GateError):
            self.g.complete("ENGINE-101", "ollama-fallback", lease["fence"], self.artifact, self.recipient)

    def test_concurrent_start_single_writer(self):
        self.g.close()
        self.g = Governor(self.base / "candidate.sqlite", clock=lambda: self.clock[0])
        self.g.create_task("ANOTHER-TASK")
        results,lock = [],threading.Lock()
        def race(builder):
            h=Governor(self.base / "candidate.sqlite",clock=lambda: self.clock[0])
            try:
                try: result=h.start("ANOTHER-TASK", builder)
                except GateError: result=None
                with lock: results.append(result)
            finally: h.close()
        ts=[threading.Thread(target=race,args=(b,)) for b in ("codex-primary","ollama-fallback")]
        for t in ts: t.start()
        for t in ts: t.join()
        self.assertEqual(sum(x is not None for x in results), 1)

    def test_expired_lease_is_fenced_by_supervisor(self):
        self.g.checkpoint("ENGINE-101", "codex-primary", 1, self.artifact)
        self.clock[0] += 61
        self.assertTrue(self.g.expire("ENGINE-101"))
        self.assertFalse(self.g.expire("ENGINE-101"))
        self.assertEqual(self.g.status("ENGINE-101")["epoch"], 2)
        with self.assertRaises(GateError):
            self.g.checkpoint("ENGINE-101", "codex-primary", 1, self.artifact)
        self.assertEqual(self.g.verify_journal()["chain"], "PASS")

    def test_no_checkpoint_blocks_handoff(self):
        self.g.fail("ENGINE-101", "codex-primary", 1, "disconnect")
        with self.assertRaises(GateError):
            self.g.prepare_standby("ENGINE-101", "ollama-fallback", self.artifact, self.qa_evidence)

    def test_validation_of_unsupported_events(self):
        with self.assertRaises(GateError):
            self.g.fail("ENGINE-101", "codex-primary", 1, "auto_pay")

    def test_checkpoint_hash_matches_original(self):
        self.assertEqual(self.g.checkpoint("ENGINE-101", "codex-primary", 1, self.artifact), hashlib.sha256(self.artifact.read_bytes()).hexdigest())
        self.assertEqual(self.g.verify_journal()["chain"],"PASS")


if __name__ == '__main__':
    unittest.main(verbosity=2)
