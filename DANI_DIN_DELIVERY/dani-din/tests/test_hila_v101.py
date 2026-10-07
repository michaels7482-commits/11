"""Canonical continuity and commitment proof survive real SQLite restarts."""
import json
from pathlib import Path
import tempfile
from concurrent.futures import ThreadPoolExecutor
import unittest

from danidin.config import Settings
from danidin.hila import Hila
from danidin.policy import PolicyError
from danidin.storage import Store, now
from danidin.truth import TruthLedger


class HilaTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = Settings(data_dir=Path(self.temp.name), models=())
        self.store = Store(self.settings)
        self.hila = Hila(self.store)
        self.truth = TruthLedger(self.store)
        self.project = self.hila.create_project("Studio project", "Finish a verifiable local task", owner="Michael",
                                                source_refs=[{"kind": "directive", "ref": "local-owner-directive"}])

    def commitment(self, due_at=None, reminder_policy=None):
        return self.hila.create_commitment(self.project["id"], "Produce a local result", owner="Michael",
                                           due_at=now() + 60 if due_at is None else due_at, reminder_policy=reminder_policy)

    def proof(self, commitment):
        raw = b"Actual recorded result of the local acceptance fixture"
        evidence = self.store.put_evidence(raw, "test.commitment-result", commitment["id"])
        checks = self.truth.evidence_checks([evidence["id"]])
        receipt = self.truth.receipt("COMMITMENT_ACCEPTANCE", commitment["id"], "VERIFIED", {"checks": checks}, [evidence["id"]])
        return evidence, receipt

    def test_project_canonical_fields_persist_and_stale_updates_are_rejected(self):
        updated = self.hila.update_project(self.project["id"], phase="EXECUTING", open_queue=[{"task": "local-research"}],
                                           blockers=["owner evidence pending"], human_gates=[{"type": "publication", "state": "PENDING"}],
                                           next_safe_action="Inspect the local evidence", expected_version=self.project["version"])
        restarted = Hila(Store(self.settings))
        self.assertEqual(restarted.state(self.project["id"]), updated)
        self.assertEqual(updated["current_goal"], "Finish a verifiable local task")
        self.assertEqual(updated["phase"], "EXECUTING")
        self.assertTrue(updated["open_queue"])
        self.assertTrue(updated["blockers"])
        self.assertTrue(updated["human_gates"])
        self.assertTrue(updated["source_of_truth_refs"])
        self.assertIsNone(updated["last_verified_receipt"])
        with self.assertRaises(PolicyError):
            restarted.update_project(self.project["id"], phase="STALE", expected_version=self.project["version"])

    def test_commitment_fulfillment_requires_bound_verified_receipt_and_intact_evidence(self):
        commitment = self.commitment()
        self.hila.transition_commitment(commitment["id"], "ACTIVE")
        with self.assertRaises(PolicyError):
            self.hila.transition_commitment(commitment["id"], "FULFILLED")
        evidence, receipt = self.proof(commitment)
        unrelated = self.truth.receipt("UNRELATED", "different-commitment", "VERIFIED", {}, [evidence["id"]])
        with self.assertRaises(PolicyError):
            self.hila.transition_commitment(commitment["id"], "FULFILLED", receipt_id=unrelated["id"])
        fulfilled = self.hila.transition_commitment(commitment["id"], "FULFILLED", receipt_id=receipt["id"], evidence_ids=[evidence["id"]])
        self.assertEqual(fulfilled["state"], "FULFILLED")
        self.assertEqual(fulfilled["evidence_ids"], [evidence["id"]])
        self.assertIsNone(fulfilled["next_reminder_at"])
        self.assertEqual(self.hila.state(self.project["id"])["last_verified_receipt"]["id"], receipt["id"])
        with self.assertRaises(ValueError):
            self.hila.transition_commitment(commitment["id"], "ACTIVE")
        with self.assertRaises(ValueError):
            self.hila.reschedule_commitment(commitment["id"], now() + 3600)

    def test_corrupt_evidence_blocks_fulfillment_and_invalidates_saved_receipt(self):
        commitment = self.commitment()
        evidence, receipt = self.proof(commitment)
        self.hila.update_project(self.project["id"], last_receipt_id=receipt["id"])
        (self.settings.evidence_dir / evidence["path"]).write_bytes(b"tampered")
        with self.assertRaises(PolicyError):
            self.hila.transition_commitment(commitment["id"], "FULFILLED", receipt_id=receipt["id"])
        state = self.hila.state(self.project["id"])
        self.assertIsNone(state["last_verified_receipt"])
        self.assertIn("integrity", state["last_receipt_error"])
        self.assertIn("Recheck", state["next_safe_action"])
        self.assertEqual(self.hila.get_commitment(commitment["id"])["state"], "OPEN")

    def test_overdue_reminders_are_local_persistent_and_rate_limited(self):
        timestamp = now()
        commitment = self.commitment(due_at=timestamp - 60, reminder_policy={"interval_seconds": 60})
        first = self.hila.detect_overdue(now_at=timestamp)
        self.assertEqual(first["newly_overdue"], 1)
        self.assertEqual(first["external_messages_sent"], 0)
        self.assertEqual(first["overdue_ids"], [commitment["id"]])
        self.assertEqual(len(first["reminders"]), 1)
        self.assertEqual(first["reminders"][0]["status"], "READY")
        evidence_id = first["reminders"][0]["evidence_id"]
        evidence = self.store.one("SELECT * FROM evidence WHERE id=?", (evidence_id,))
        recorded = json.loads((self.settings.evidence_dir / evidence["path"]).read_bytes())
        self.assertEqual(recorded["action"], "owner_inbox")
        self.assertEqual(recorded["commitment_id"], commitment["id"])
        restarted = Hila(Store(self.settings))
        second = restarted.reconcile_boot(now_at=timestamp + 30)
        self.assertEqual(second["newly_overdue"], 0)
        self.assertEqual(second["reminders"], [])
        third = restarted.detect_overdue(now_at=timestamp + 61)
        self.assertEqual(len(third["reminders"]), 1)
        self.assertEqual(restarted.get_commitment(commitment["id"])["state"], "OVERDUE")
        self.assertEqual(len(restarted.state(self.project["id"])["reminders"]), 2)
        self.assertTrue(self.store.verify_events()["ok"])
        self.assertTrue(self.store.verify_evidence()["ok"])

    def test_concurrent_detection_claims_only_one_local_reminder(self):
        timestamp = now()
        commitment = self.commitment(due_at=timestamp - 5)
        other = Hila(Store(self.settings))
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda hila: hila.detect_overdue(now_at=timestamp), [self.hila, other]))
        self.assertEqual(sum(result["newly_overdue"] for result in results), 1)
        reminders = self.store.all("SELECT * FROM commitment_reminders WHERE commitment_id=?", (commitment["id"],))
        self.assertEqual(len(reminders), 1)
        self.assertEqual(reminders[0]["status"], "READY")
        self.assertTrue(self.store.verify_events()["ok"])

    def test_reconcile_finishes_crash_allocated_reminder_and_reschedule_acknowledges_it(self):
        timestamp = now()
        commitment = self.commitment(due_at=timestamp - 20)
        # Simulate the durable transaction boundary before evidence materialization.
        self.store.execute("INSERT INTO commitment_reminders(id,commitment_id,scheduled_for,action,status,created_at) VALUES(?,?,?,?,?,?)",
                           ("interrupted-reminder", commitment["id"], timestamp - 20, "owner_inbox", "PENDING", timestamp))
        self.store.execute("UPDATE commitments SET state='OVERDUE',next_reminder_at=? WHERE id=?", (timestamp + 3600, commitment["id"]))
        restarted = Hila(Store(self.settings))
        restarted.reconcile_boot(now_at=timestamp)
        reminder = self.store.one("SELECT * FROM commitment_reminders WHERE id='interrupted-reminder'")
        self.assertEqual(reminder["status"], "READY")
        self.assertIsNotNone(reminder["evidence_id"])
        rescheduled = restarted.reschedule_commitment(commitment["id"], timestamp + 7200, reason="Owner moved the deadline")
        self.assertEqual(rescheduled["state"], "OPEN")
        self.assertEqual(self.store.one("SELECT status FROM commitment_reminders WHERE id='interrupted-reminder'")["status"], "ACKNOWLEDGED")

    def test_future_disabled_and_terminal_commitments_do_not_emit_reminders(self):
        timestamp = now()
        future = self.commitment(due_at=timestamp + 100)
        disabled = self.commitment(due_at=timestamp - 100, reminder_policy={"enabled": False})
        cancelled = self.commitment(due_at=timestamp - 200)
        self.hila.transition_commitment(cancelled["id"], "CANCELLED")
        result = self.hila.detect_overdue(now_at=timestamp)
        self.assertEqual(result["overdue_ids"], [disabled["id"]])
        self.assertEqual(result["reminders"], [])
        self.assertEqual(self.hila.get_commitment(future["id"])["state"], "OPEN")
        with self.assertRaises(ValueError):
            self.hila.transition_commitment(future["id"], "OVERDUE")
        with self.assertRaises(ValueError):
            self.hila.transition_commitment(cancelled["id"], "ACTIVE")
        with self.assertRaises(ValueError):
            self.commitment(reminder_policy={"action": "send_email"})


if __name__ == "__main__":
    unittest.main()
