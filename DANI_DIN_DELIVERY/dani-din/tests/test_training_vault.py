"""Exercise the real lab and its local evidence; no subprocess test runner."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from danidin.config import Settings
from danidin.policy import PolicyError
from danidin.storage import Store, canonical_json, now, uid
from danidin.training import TrainingLab
from danidin.vault import InventionVault


class LocalDataCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = Settings(data_dir=Path(self.temp.name), models=(), job_timeout=5, lease_seconds=15)
        self.store = Store(self.settings)


class TrainingTests(LocalDataCase):
    def test_real_failure_drills_persist_proof_without_injecting_owner_data(self):
        memory_id = uid()
        self.store.execute("INSERT INTO memories(id,kind,content,provenance,confidence,created_at) VALUES(?,?,?,?,?,?)",
                           (memory_id, "STATED", "Owner memory must stay intact", "user", 1.0, now()))
        original = self.store.put_evidence(b"owner original artifact", "owner.note", "owner")
        fixture = self.settings.fixtures_dir / "owner.txt"
        fixture.write_bytes(b"owner fixture")

        report = TrainingLab(self.store, self.settings).run()
        self.assertEqual(report["status"], "PASSED", report)
        self.assertEqual(report["counts"], {"passed": 6, "failed": 0, "skipped": 0})
        self.assertEqual(len(report["drills"]), 6)
        self.assertTrue(report["not_covered"])
        self.assertEqual(self.store.one("SELECT content FROM memories WHERE id=?", (memory_id,))["content"],
                         "Owner memory must stay intact")
        self.assertEqual((self.settings.evidence_dir / original["path"]).read_bytes(), b"owner original artifact")
        self.assertEqual(fixture.read_bytes(), b"owner fixture")
        for table in ("leases", "sources", "missions", "jobs", "findings"):
            self.assertEqual(self.store.one(f"SELECT count(*) AS n FROM {table}")["n"], 0, table)
        self.assertEqual(list(self.settings.snapshots_dir.iterdir()), [])
        self.assertEqual(self.store.one("SELECT count(*) AS n FROM lessons")["n"], 6)
        self.assertEqual(self.store.one("SELECT count(*) AS n FROM evidence")["n"], 8)
        self.assertTrue(self.store.verify_evidence()["ok"])
        self.assertTrue(self.store.verify_events()["ok"])

        for drill in report["drills"]:
            self.assertEqual(drill["status"], "PASSED")
            self.assertTrue(drill["expected"])
            self.assertTrue(drill["observed"])
            self.assertGreaterEqual(drill["duration_seconds"], 0)
            artifact = self.store.one("SELECT * FROM evidence WHERE id=?", (drill["evidence"]["id"],))
            raw = (self.settings.evidence_dir / artifact["path"]).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), drill["evidence"]["sha256"])
            persisted = json.loads(raw)
            self.assertEqual(persisted["observed"], drill["observed"])
            self.assertEqual(persisted["status"], drill["status"])
        report_raw = (self.settings.evidence_dir / report["evidence"]["path"]).read_bytes()
        self.assertEqual(hashlib.sha256(report_raw).hexdigest(), report["evidence"]["sha256"])
        self.assertEqual(json.loads(report_raw)["counts"], report["counts"])

    def test_lab_has_a_bounded_failure_result_without_claiming_a_repair(self):
        class FailedLab(TrainingLab):
            def _drills(self):
                def actual_invalid_path(store, settings):
                    from danidin.policy import safe_path
                    safe_path(settings.evidence_dir, "../escape")
                return [("invalid_lab_input", "Record the failure honestly", actual_invalid_path, "Inspect input")]

        report = FailedLab(self.store, self.settings).run()
        self.assertEqual(report["status"], "FAILED")
        self.assertEqual(report["counts"], {"passed": 0, "failed": 1, "skipped": 0})
        observation = report["drills"][0]["observed"]
        self.assertEqual(observation["error_type"], "PolicyError")
        lesson = self.store.one("SELECT * FROM lessons")
        self.assertEqual(lesson["result"], "FAILED")
        self.assertIn("No repair performed", lesson["fix"])
        self.assertTrue(self.store.verify_evidence()["ok"])

    def test_overlapping_run_is_rejected(self):
        lab = TrainingLab(self.store, self.settings)
        lab._run_lock.acquire()
        try:
            with self.assertRaises(PolicyError):
                lab.run()
        finally:
            lab._run_lock.release()
        self.assertEqual(self.store.one("SELECT count(*) AS n FROM lessons")["n"], 0)


class InventionVaultTests(LocalDataCase):
    def test_private_note_has_hash_and_unverified_prior_art(self):
        vault = InventionVault(self.store)
        invention = vault.add("Local battery idea", "Store intermittent power", "Reversible local energy circuit", "May improve reuse")
        self.assertEqual(invention["prior_art_status"], "UNVERIFIED")
        self.assertTrue(invention["integrity_ok"])
        self.assertIn("No prior-art", invention["notice"])
        self.assertEqual(vault.get(invention["id"]), invention)
        self.assertEqual(vault.list(), [invention])
        self.assertTrue(self.store.verify_events()["ok"])
        self.assertEqual(self.store.one("SELECT count(*) AS n FROM disclosures")["n"], 0)

    def test_export_is_a_pending_local_preview_with_no_disclosure_or_file(self):
        vault = InventionVault(self.store)
        invention = vault.add("Circuit", "Storage", "Local circuit")
        before_files = list((self.settings.data_dir / "exports").iterdir())
        result = vault.export_preview(invention["id"])
        self.assertEqual(result["action_type"], "invention.export")
        self.assertEqual(result["status"], "PENDING")
        self.assertFalse(result["exported"])
        self.assertFalse(result["disclosed"])
        self.assertGreater(result["expires_at"], result["created_at"])
        self.assertEqual(result["preview"]["content_hash"], invention["hash"])
        preview = dict(result["preview"])
        given_hash = preview.pop("preview_hash")
        self.assertEqual(given_hash, hashlib.sha256(canonical_json(preview).encode()).hexdigest())
        stored = self.store.one("SELECT * FROM approvals WHERE id=?", (result["id"],))
        self.assertEqual(json.loads(stored["preview_json"]), result["preview"])
        self.assertEqual(list((self.settings.data_dir / "exports").iterdir()), before_files)
        self.assertEqual(self.store.one("SELECT count(*) AS n FROM disclosures")["n"], 0)
        with self.assertRaises(PolicyError):
            vault.export_preview(invention["id"], destination="https://example.com")

    def test_tampered_note_cannot_be_exported(self):
        vault = InventionVault(self.store)
        invention = vault.add("Circuit", "Storage", "Local circuit")
        self.store.execute("UPDATE inventions SET mechanism='changed without matching hash' WHERE id=?", (invention["id"],))
        self.assertFalse(vault.list()[0]["integrity_ok"])
        with self.assertRaises(PolicyError):
            vault.get(invention["id"])
        with self.assertRaises(PolicyError):
            vault.export_preview(invention["id"])
        self.assertEqual(self.store.one("SELECT count(*) AS n FROM approvals")["n"], 0)

    def test_empty_oversized_and_missing_input_are_rejected(self):
        vault = InventionVault(self.store)
        for invalid in ("", "   ", "x" * 301, "null\x00"):
            with self.subTest(invalid_length=len(invalid)):
                with self.assertRaises(ValueError):
                    vault.add(invalid, "problem", "mechanism")
        with self.assertRaises(ValueError):
            vault.add("title", 12, "mechanism")
        with self.assertRaises(KeyError):
            vault.get("missing")
        self.assertEqual(vault.list(), [])


if __name__ == "__main__":
    unittest.main()
