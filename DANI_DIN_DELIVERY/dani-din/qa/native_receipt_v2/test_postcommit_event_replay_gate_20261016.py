"""V101 isolated QA regression: native audit event must survive restart intact.

Only ephemeral SQLite from the pre-existing QA fixture is touched.
Expected baseline GREEN; two mutations are RED until authorized ENGINE fix.
This test does not change the LIVE binder, writer, queue, device or state.
Run from repo's dani-din directory:
 python -B -m unittest discover -s qa/native_receipt_v2 -p test_postcommit_event_replay_gate_20261016.py -v
"""
import unittest
from test_receipt_authority_v2 import NativeV2Tests


class PostCommitEventIntegrityGate(unittest.TestCase):
    def setUp(self):
        self.fixture = NativeV2Tests(
            methodName="test_01_real_source_artifact_sign_consume_restart_verify"
        )
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def _finish_verified_receipt(self):
        f = self.fixture
        f.start()
        receipt = f.issue()
        f.consume(receipt)
        f.conn.execute("UPDATE jobs SET status='DONE'")
        f.conn.execute("UPDATE sovereign_execution_bindings SET state='DONE'")
        f.conn.execute("UPDATE approvals SET status='EXECUTED'")
        f.conn.commit()
        self.assertTrue(f._verified_recovery(receipt), "Baseline signed DONE receipt must verify")
        return receipt

    def test_baseline_signed_native_done(self):
        self._finish_verified_receipt()

    def test_after_restart_changed_event_hash_must_fail_closed(self):
        receipt = self._finish_verified_receipt()
        self.fixture.conn.execute(
            "UPDATE events SET hash=? WHERE id=?",
            ("f" * 64, self.fixture.payload["audit_event_id"]),
        )
        self.assertFalse(
            self.fixture._verified_recovery(receipt),
            "RELEASE BLOCK: signed receipt accepted after authoritative audit-event hash drift",
        )

    def test_after_restart_missing_event_must_fail_closed(self):
        receipt = self._finish_verified_receipt()
        self.fixture.conn.execute(
            "DELETE FROM events WHERE id=?", (self.fixture.payload["audit_event_id"],)
        )
        self.assertFalse(
            self.fixture._verified_recovery(receipt),
            "RELEASE BLOCK: signed receipt accepted after audit-event row deletion",
        )


if __name__ == "__main__":
    unittest.main()
