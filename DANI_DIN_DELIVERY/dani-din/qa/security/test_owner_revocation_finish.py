"""V101 QA ONLY: owner-grant revocation must fail closed before DONE.
Pinned reproduction target: sovereign_queue_binding.py SHA256 A957D133AB777364132E244BCE04A3E4C66F759C0126735E5221C2235525854E.
Expected before ENGINE candidate fix: one positive PASS, four negative FAIL.
Use a temporary SQLite database and temporary export file only; never touch LIVE.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from danidin.sovereign_queue_binding import (  # noqa: E402
    BindingRejected, ExistingQueueBinder, ReconcileRequired, VerifiedClaim,
)

class TestStore:
    def __init__(self, path):
        self.path = path
    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

class OwnerApprovalRevocationQA(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory(prefix="v101_qa_")
        root = Path(self.scratch.name)
        self.exports = root / "exports"
        self.exports.mkdir()
        self.output = self.exports / "report.txt"
        self.content = "isolated QA proof only\n"
        self.output.write_text(self.content, encoding="utf-8")
        self.digest = hashlib.sha256(self.content.encode()).hexdigest()
        self.claim = VerifiedClaim("qa-mission", "qa-holder", 13, 900, "qa-receipt", "qa-device", "LOCAL_REPORT_EXPORT")
        self.store = TestStore(root / "qa.sqlite")
        with self.store.connect() as db:
            db.executescript("""
                CREATE TABLE sovereign_execution_bindings(
                    mission_id TEXT PRIMARY KEY, approval_id TEXT, device_id TEXT,
                    queue_receipt TEXT, state TEXT, holder TEXT,
                    fencing_token INTEGER, lease_expires INTEGER,
                    artifact_rel TEXT, artifact_sha256 TEXT);
                CREATE TABLE approvals(
                    id TEXT PRIMARY KEY, action_type TEXT, status TEXT, preview_json TEXT);
            """)
            db.execute(
                "INSERT INTO sovereign_execution_bindings VALUES (?,?,?,?,?,?,?,?,NULL,NULL)",
                ("qa-mission", "owner-grant", "qa-device", "qa-receipt", "RUNNING", "qa-holder", 13, 900))
            preview = {"mission_id":"qa-mission","path":"report.txt","sha256":self.digest,"content":self.content}
            db.execute("INSERT INTO approvals VALUES (?,?,?,?)",
                       ("export-grant", "report.export", "EXECUTED", json.dumps(preview)))
        self.binder = ExistingQueueBinder(self.store)

    def tearDown(self):
        self.scratch.cleanup()

    def grant_status(self, state):
        if state is not None:
            with self.store.connect() as db:
                db.execute("INSERT INTO approvals VALUES (?,?,?,?)",
                           ("owner-grant", "sovereign.dispatch", state, "{}"))

    def finish(self):
        return self.binder.verify_and_finish(
            self.claim, export_approval_id="export-grant",
            output_root=self.exports, output_file=self.output,
            now=100, stop_reader=lambda: False)

    def database_state(self):
        with self.store.connect() as db:
            return db.execute(
                "SELECT state FROM sovereign_execution_bindings WHERE mission_id='qa-mission'"
            ).fetchone()[0]

    def test_positive_current_owner_grant(self):
        self.grant_status("EXECUTING")
        result = self.finish()
        self.assertEqual(result["artifact_sha256"], self.digest)
        self.assertEqual(self.database_state(), "DONE")

    def assert_denied(self, state):
        self.grant_status(state)
        with self.assertRaises((BindingRejected, ReconcileRequired)):
            self.finish()
        self.assertEqual(self.database_state(), "RUNNING", "P0 false DONE after revoked owner grant")

    def test_revoked_grant_denied(self):
        self.assert_denied("REVOKED")
    def test_expired_grant_denied(self):
        self.assert_denied("EXPIRED")
    def test_reset_grant_denied(self):
        self.assert_denied("APPROVED")
    def test_missing_grant_denied(self):
        self.assert_denied(None)

if __name__ == "__main__":
    unittest.main(verbosity=2)
