"""V101 independent QA: exact-source, temporary SQLite only, no LIVE writer, no external access."""
import hashlib, importlib.util, json, os, pathlib, unittest
import test_receipt_authority_v2_owner_isolated as base

HERE = pathlib.Path(__file__).resolve().parent
TARGET = pathlib.Path(os.environ.get("V101_QA_MODULE_PATH", str(HERE / "receipt_authority_v2.py"))).resolve()
PIN = os.environ.get("V101_QA_SOURCE_SHA256", "").lower()
ACTUAL = hashlib.sha256(TARGET.read_bytes()).hexdigest()
if len(PIN) != 64 or ACTUAL != PIN:
    raise RuntimeError("STOP: exact source SHA256 not verified: " + ACTUAL)
if not TARGET.is_relative_to(HERE):
    raise RuntimeError("STOP: QA-only module path required")
spec = importlib.util.spec_from_file_location("qa_v2_pinned", TARGET)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
base.auth = mod

class EventJobIdentity(unittest.TestCase):
    def setUp(self):
        self.f = base.ReceiptV2OwnerIsolated(methodName="test_signed_owner_receipt_and_consume")
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        with self.f.fx.store.connect() as c:
            c.execute("ALTER TABLE events ADD COLUMN payload_json TEXT")
        self.set_event(job_id="job-1", mission_id="task-1")

    def set_event(self, **values):
        with self.f.fx.store.connect() as c:
            c.execute("UPDATE events SET payload_json=? WHERE id=9",
                      (json.dumps(values, sort_keys=True),))

    def test_00_legitimate_job_bound_event(self):
        receipt = self.f.issue()
        self.assertTrue(self.f.consume(receipt)["verified"])

    def test_01_unrelated_job_event_must_block_issuance(self):
        self.set_event(job_id="unrelated-job", mission_id="task-1")
        with self.assertRaises(mod.ReceiptDenied):
            self.f.issue()

    def test_02_wrong_mission_event_must_block_issuance(self):
        self.set_event(job_id="job-1", mission_id="unrelated-mission")
        with self.assertRaises(mod.ReceiptDenied):
            self.f.issue()

    def test_03_event_rebound_after_issue_must_block_consume(self):
        receipt = self.f.issue()
        self.set_event(job_id="unrelated-job", mission_id="unrelated-mission")
        with self.assertRaises(mod.ReceiptDenied):
            self.f.consume(receipt)

    def test_04_event_without_job_identity_must_block_issuance(self):
        self.set_event()
        with self.assertRaises(mod.ReceiptDenied):
            self.f.issue()

    def test_05_recovery_must_refuse_cross_job_event(self):
        receipt = self.f.issue()
        self.f.finish_fixture(receipt)
        self.set_event(job_id="unrelated-job", mission_id="unrelated-mission")
        self.assertFalse(self.f.verify_recovered(receipt))

if __name__ == "__main__":
    print("QA_SOURCE_SHA256=" + ACTUAL, flush=True)
    unittest.main(verbosity=2)
