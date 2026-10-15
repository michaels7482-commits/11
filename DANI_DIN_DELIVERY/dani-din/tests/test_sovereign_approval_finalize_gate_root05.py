"""V101 isolated QA: an owner approval revoked after claim must block DONE.

Test the actual ExistingQueueBinder candidate in a disposable SQLite database.
No runtime engine, no server, no physical machine, and no LIVE mutations.
The current candidate is EXPECTED to fail the revoked/missing-approval tests:
its final UPDATE approvals ... status='EXECUTING' ignores rowcount.

Acceptance for ENGINE writer: all tests GREEN on one exact source revision;
roll back to the unmodified candidate if the remediation changes live behavior.
"""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from danidin.sovereign_queue_binding import (
    ExistingQueueBinder, VerifiedClaim, BindingRejected, ReconcileRequired,
)


class DisposableStore:
    def __init__(self, path: Path):
        self.path = path

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        finally:
            connection.close()


class ApprovalFinalizationGate(unittest.TestCase):
    NOW = 1_798_000_000

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="v101-qa-approval-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.file = self.root / "safe-report.txt"
        self.text = "V101 safe isolated QA report\n"
        self.file.write_text(self.text, encoding="utf-8")
        digest = hashlib.sha256(self.file.read_bytes()).hexdigest()
        self.store = DisposableStore(self.root / "fixture.sqlite3")
        self.binder = ExistingQueueBinder(self.store)
        self.claim = VerifiedClaim(
            mission_id="m-test-01", holder="w-test-01", fencing_token=7,
            lease_expires=self.NOW + 100, receipt="queue-receipt",
            device_id="laptop-fixture", capability="LOCAL_REPORT_EXPORT",
        )
        with self.store.connect() as db:
            db.executescript("""
                CREATE TABLE sovereign_execution_bindings (
                    mission_id TEXT PRIMARY KEY, approval_id TEXT, state TEXT,
                    holder TEXT, fencing_token INTEGER, lease_expires INTEGER,
                    device_id TEXT, queue_receipt TEXT, artifact_rel TEXT,
                    artifact_sha256 TEXT
                );
                CREATE TABLE approvals (
                    id TEXT PRIMARY KEY, action_type TEXT, status TEXT,
                    preview_json TEXT
                );
            """)
            db.execute("""INSERT INTO sovereign_execution_bindings
                (mission_id,approval_id,state,holder,fencing_token,lease_expires,
                 device_id,queue_receipt)
                VALUES (?,?,?,?,?,?,?,?)""", (
                    self.claim.mission_id, "owner-dispatch", "RUNNING",
                    self.claim.holder, self.claim.fencing_token,
                    self.claim.lease_expires, self.claim.device_id,
                    self.claim.receipt,
                ))
            db.execute("INSERT INTO approvals VALUES (?,?,?,?)", (
                "owner-dispatch", "sovereign.dispatch", "EXECUTING", "{}",
            ))
            db.execute("INSERT INTO approvals VALUES (?,?,?,?)", (
                "export-approval", "report.export", "EXECUTED",
                json.dumps({
                    "mission_id": self.claim.mission_id,
                    "path": self.file.name, "sha256": digest,
                    "content": self.text,
                }),
            ))

    def finish(self):
        return self.binder.verify_and_finish(
            self.claim, export_approval_id="export-approval",
            output_root=self.root, output_file=self.file,
            now=self.NOW, stop_reader=lambda: False,
        )

    def state(self):
        with self.store.connect() as db:
            binding = db.execute(
                "SELECT state FROM sovereign_execution_bindings WHERE mission_id=?",
                (self.claim.mission_id,),
            ).fetchone()[0]
            approval = db.execute(
                "SELECT status FROM approvals WHERE id='owner-dispatch'",
            ).fetchone()
        return binding, None if approval is None else approval[0]

    def test_valid_executing_approval_can_finish(self):
        result = self.finish()
        self.assertTrue(result["verified_readback"])
        self.assertEqual(self.state(), ("DONE", "EXECUTED"))

    def test_revoked_owner_approval_rejects_without_done(self):
        with self.store.connect() as db:
            db.execute("UPDATE approvals SET status='REVOKED' WHERE id='owner-dispatch'")
        with self.assertRaises((BindingRejected, ReconcileRequired)):
            self.finish()
        self.assertEqual(self.state(), ("RUNNING", "REVOKED"))

    def test_missing_owner_approval_rejects_without_done(self):
        with self.store.connect() as db:
            db.execute("DELETE FROM approvals WHERE id='owner-dispatch'")
        with self.assertRaises((BindingRejected, ReconcileRequired)):
            self.finish()
        self.assertEqual(self.state(), ("RUNNING", None))

    def test_expired_lease_rejects_without_done(self):
        with self.store.connect() as db:
            db.execute(
                "UPDATE sovereign_execution_bindings SET lease_expires=? WHERE mission_id=?",
                (self.NOW, self.claim.mission_id),
            )
        with self.assertRaises(ReconcileRequired):
            self.finish()
        self.assertEqual(self.state(), ("RUNNING", "EXECUTING"))


if __name__ == "__main__":
    unittest.main()
