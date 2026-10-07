"""Backup guarantees, using only disposable runtime data."""

import inspect
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from danidin.config import Settings
from danidin.engine import Engine
from danidin.storage import Store


class SnapshotTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = Settings(data_dir=Path(self.temp.name), models=(), embedding_model="")
        self.settings.ensure()
        self.store = Store(self.settings)
        self.engine = Engine(self.store, self.settings)
        self.addAsyncCleanup(self.engine.stop)

    async def run_once(self):
        result = self.engine.run_once()
        return await result if inspect.isawaitable(result) else result

    async def completed_mission(self):
        (self.settings.fixtures_dir / "proof.txt").write_text(
            "Public evidence. A solar research grant offers 1000 dollars. Method and date: 2026-10-05.",
            encoding="utf-8",
        )
        source = self.engine.create_source("fixture://proof.txt", license="CC0", terms_checked=True)
        mission = self.engine.create_mission("Proof", "Research grants", [source["id"]])
        for _ in range(20):
            if not await self.run_once():
                break
        self.assertEqual(self.store.one("SELECT status FROM missions WHERE id=?", (mission["id"],))["status"], "DONE")
        return mission

    async def test_snapshot_restores_a_consistent_database_and_evidence(self):
        mission = await self.completed_mission()
        snapshot = self.engine.snapshots.create()
        name = snapshot["name"]
        self.assertTrue(self.engine.snapshots.verify(name)["ok"])
        before = self.store.one("SELECT COUNT(*) AS n FROM findings")["n"]
        self.store.execute("DELETE FROM mission_findings")
        # V101 persists signal assessments with a provenance FK to findings.
        self.store.execute("DELETE FROM signals")
        self.store.execute("DELETE FROM findings")
        self.store.execute("UPDATE missions SET title='Changed after snapshot' WHERE id=?", (mission["id"],))
        self.assertEqual(self.store.one("SELECT COUNT(*) AS n FROM findings")["n"], 0)
        self.engine.snapshots.restore(name)
        self.assertEqual(self.store.one("SELECT COUNT(*) AS n FROM findings")["n"], before)
        self.assertEqual(self.store.one("SELECT title FROM missions WHERE id=?", (mission["id"],))["title"], "Proof")
        self.assertEqual(self.store.one("SELECT status FROM missions WHERE id=?", (mission["id"],))["status"], "DONE")
        self.assertTrue(self.store.verify_evidence()["ok"])
        self.assertTrue(self.store.verify_events()["ok"])
        self.assertGreaterEqual(len(list(self.settings.snapshots_dir.iterdir())), 2, "Restore needs a pre-restore safety backup")

    async def test_corrupt_snapshot_is_rejected_before_live_state_changes(self):
        mission = await self.completed_mission()
        snapshot = self.engine.snapshots.create()
        name = snapshot["name"]
        path = Path(snapshot["path"])
        with zipfile.ZipFile(path) as archive:
            files = {item.filename: archive.read(item) for item in archive.infolist()}
        data_name = next(filename for filename in files if filename != "manifest.json")
        files[data_name] = b"tampered backup"
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            for filename, data in files.items():
                archive.writestr(filename, data)
        self.assertFalse(self.engine.snapshots.verify(name)["ok"])
        with self.assertRaises((ValueError, RuntimeError)):
            self.engine.snapshots.restore(name)
        self.assertEqual(self.store.one("SELECT status FROM missions WHERE id=?", (mission["id"],))["status"], "DONE")
        self.assertTrue(self.store.verify_evidence()["ok"])

    async def test_snapshot_rejects_manifest_rewrite_even_when_hashes_are_recomputed(self):
        await self.completed_mission()
        snapshot = self.engine.snapshots.create()
        path = Path(snapshot["path"])
        with zipfile.ZipFile(path) as archive:
            files = {item.filename: archive.read(item) for item in archive.infolist()}
        import json, hashlib
        manifest = json.loads(files["manifest.json"])
        target = next(name for name in manifest["files"] if name != "dani.db")
        files[target] = b"attacker-rewritten-payload"
        manifest["files"][target] = hashlib.sha256(files[target]).hexdigest()
        files["manifest.json"] = json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            for filename, data in files.items():
                archive.writestr(filename, data)
        result = self.engine.snapshots.verify(snapshot["name"])
        self.assertFalse(result["ok"])
        self.assertIn("signature", result["error"].lower())

    async def test_snapshot_is_bound_to_local_recovery_identity(self):
        await self.completed_mission()
        snapshot = self.engine.snapshots.create()
        with tempfile.TemporaryDirectory() as other_root:
            other_settings = Settings(data_dir=Path(other_root), models=(), embedding_model="")
            other_settings.ensure()
            other_store = Store(other_settings)
            other_engine = Engine(other_store, other_settings)
            self.addAsyncCleanup(other_engine.stop)
            copied = other_settings.snapshots_dir / snapshot["name"]
            copied.write_bytes(Path(snapshot["path"]).read_bytes())
            result = other_engine.snapshots.verify(snapshot["name"])
            self.assertFalse(result["ok"])
            self.assertIn("identity", result["error"].lower())

    async def test_restore_rejects_path_escape(self):
        for name in ("../outside", "/tmp/outside"):
            with self.subTest(name=name):
                with self.assertRaises((ValueError, RuntimeError)):
                    self.engine.snapshots.restore(name)

    async def test_restore_requires_stopped_worker(self):
        snapshot = self.engine.snapshots.create()
        self.engine.start()
        try:
            with self.assertRaises((ValueError, RuntimeError)):
                self.engine.snapshots.restore(snapshot["name"])
        finally:
            await self.engine.stop()

    async def test_restore_from_another_engine_rejects_an_active_worker(self):
        snapshot = self.engine.snapshots.create()
        other = Engine(Store(self.settings), self.settings)
        self.addAsyncCleanup(other.stop)
        self.engine.start()
        try:
            with self.assertRaises((ValueError, RuntimeError)):
                other.snapshots.restore(snapshot["name"])
        finally:
            await self.engine.stop()

    async def test_restore_does_not_reactivate_old_leases_or_approvals(self):
        mission = await self.completed_mission()
        lease = self.engine.policy.grant(
            "scout", ["source.fetch"], {"source_ids": ["source-id"]}
        )
        approval = self.engine.export_mission(mission["id"])
        self.engine.decide(approval["id"], True)
        snapshot = self.engine.snapshots.create()
        self.engine.policy.revoke(lease["id"])
        self.engine.snapshots.restore(snapshot["name"])
        with self.assertRaises(ValueError):
            self.engine.policy.check(lease["id"], "scout", "source.fetch", "source-id")
        with self.assertRaises(ValueError):
            self.engine.execute_export(approval["id"])

    async def test_verified_backup_can_repair_corrupt_live_evidence(self):
        await self.completed_mission()
        snapshot = self.engine.snapshots.create()
        item = self.store.one("SELECT * FROM evidence LIMIT 1")
        path = self.settings.evidence_dir / item["path"]
        original = path.read_bytes()
        path.write_bytes(b"corrupt live evidence")
        self.assertFalse(self.store.verify_evidence()["ok"])
        result = self.engine.snapshots.restore(snapshot["name"])
        self.assertEqual(path.read_bytes(), original)
        self.assertTrue(self.store.verify_evidence()["ok"])
        self.assertTrue(self.store.verify_events()["ok"])
        self.assertFalse(
            self.engine.snapshots.verify(result["safety_snapshot"])["ok"],
            "Corrupt pre-restore evidence must be labeled forensic and never verified as a clean backup",
        )

    async def test_restart_completes_an_interrupted_restore_from_its_journal(self):
        mission = await self.completed_mission()
        snapshot = self.engine.snapshots.create()
        self.store.execute("UPDATE missions SET title='Changed after snapshot' WHERE id=?", (mission["id"],))
        # Simulate interruption after the restore intention is persisted, before
        # any payload is applied. A new engine must complete that intention.
        with patch.object(self.engine.snapshots, "_apply", side_effect=RuntimeError("simulated process interruption")):
            with self.assertRaises(RuntimeError):
                self.engine.snapshots.restore(snapshot["name"])
        restarted = Engine(Store(self.settings), self.settings)
        self.addAsyncCleanup(restarted.stop)
        self.assertEqual(
            self.store.one("SELECT title FROM missions WHERE id=?", (mission["id"],))["title"],
            "Proof",
        )
        self.assertTrue(self.store.verify_evidence()["ok"])
        self.assertTrue(self.store.verify_events()["ok"])
        self.assertFalse((self.settings.data_dir / "restore-journal.json").exists())

    async def test_restore_cannot_reset_an_exhausted_retry_budget(self):
        (self.settings.fixtures_dir / "proof.txt").write_text("Public research evidence.", encoding="utf-8")
        source = self.engine.create_source("fixture://proof.txt", license="CC0", terms_checked=True)
        mission = self.engine.create_mission("Retry budget", "Find evidence", [source["id"]])
        job = self.store.one("SELECT * FROM jobs WHERE mission_id=? LIMIT 1", (mission["id"],))
        self.store.execute(
            "UPDATE jobs SET status='RUNNING', attempts=max_attempts, locked_until=0 WHERE id=?",
            (job["id"],),
        )
        snapshot = self.engine.snapshots.create()
        self.engine.snapshots.restore(snapshot["name"])
        for _ in range(10):
            if not await self.run_once():
                break
        jobs = self.store.all("SELECT * FROM jobs WHERE mission_id=?", (mission["id"],))
        self.assertTrue(all(row["attempts"] <= row["max_attempts"] for row in jobs))
        exhausted = self.store.one("SELECT * FROM jobs WHERE id=?", (job["id"],))
        self.assertEqual(exhausted["status"], "FAILED")


if __name__ == "__main__":
    unittest.main()
