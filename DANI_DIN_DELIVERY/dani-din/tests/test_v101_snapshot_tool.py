from __future__ import annotations

import importlib.util
from contextlib import closing
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).parents[1] / "tools" / "v101_snapshot.py"
SPEC = importlib.util.spec_from_file_location("v101_snapshot_tool", MODULE_PATH)
snapshot = importlib.util.module_from_spec(SPEC)
if SPEC.loader is None:
    raise RuntimeError("snapshot tool loader unavailable")
SPEC.loader.exec_module(snapshot)

IDENTITY = {
    "device_id": "DD-TEST-VM",
    "owner_sid": "S-1-5-21-1000-2000-3000-1001",
    "source_git_sha": "7ff41ed01122f041c269602818d12f1dfb2a2a1f",
}
AUTH_KEY = b"test-recovery-identity-key-with-at-least-32-bytes"


def make_database(path: Path, *, wal: bool = False) -> sqlite3.Connection:
    connection = sqlite3.connect(path)
    if (wal
            and connection.execute("PRAGMA journal_mode=WAL").fetchone()[0] != "wal"):
        raise RuntimeError("WAL mode unavailable in test fixture")
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("CREATE TABLE parent(id INTEGER PRIMARY KEY, value TEXT NOT NULL)")
    connection.execute(
        "CREATE TABLE child(id INTEGER PRIMARY KEY, parent_id INTEGER REFERENCES parent(id))"
    )
    connection.execute("INSERT INTO parent(value) VALUES ('preserved from WAL')")
    connection.execute("INSERT INTO child(parent_id) VALUES (1)")
    connection.commit()
    return connection


class SnapshotToolTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)

    def tearDown(self):
        self.temporary.cleanup()

    def test_active_wal_snapshot_and_isolated_restore_preserve_records(self):
        source = self.root / "live" / "dani.db"
        source.parent.mkdir()
        connection = make_database(source, wal=True)
        try:
            self.assertTrue((source.parent / "dani.db-wal").is_file())
            created = snapshot.create(source, self.root / "snapshots",
                                      auth_key=AUTH_KEY, **IDENTITY)
        finally:
            connection.close()

        saved = Path(created["snapshot"])
        verified = snapshot.verify(saved, AUTH_KEY, expected_identity=IDENTITY)
        restored = snapshot.restore_drill(saved, self.root / "restore", AUTH_KEY, expected_identity=IDENTITY)

        self.assertEqual(created["status"], "SNAPSHOT_CREATED_AND_VERIFIED")
        self.assertEqual(verified["file_count"], 2)
        self.assertEqual(restored["status"], "ISOLATED_RESTORE_DRILL_PASS")
        self.assertFalse(restored["live_db_overwritten"])
        with closing(sqlite3.connect(Path(restored["restored_to"]) / "dani.db")) as check:
            self.assertEqual(check.execute("SELECT value FROM parent").fetchall(), [
                ("preserved from WAL",)
            ])
            self.assertEqual(check.execute("SELECT count(*) FROM child").fetchone()[0], 1)

        manifest = json.loads((saved / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["provenance"], IDENTITY)
        self.assertFalse(manifest["independent_media_proven"])

    def test_missing_and_corrupt_source_fail_closed(self):
        with self.assertRaisesRegex(snapshot.SnapshotError, "SOURCE_SQLITE_MISSING"):
            snapshot.create(self.root / "missing.db", self.root / "snapshots",
                            auth_key=AUTH_KEY, **IDENTITY)

        corrupt = self.root / "corrupt.db"
        corrupt.write_bytes(b"not a sqlite database")
        with self.assertRaises(sqlite3.DatabaseError):
            snapshot.create(corrupt, self.root / "snapshots",
                            auth_key=AUTH_KEY, **IDENTITY)

    def test_modified_payload_and_manifest_fail_closed(self):
        source = self.root / "dani.db"
        make_database(source).close()
        saved = Path(snapshot.create(source, self.root / "snapshots",
                                     auth_key=AUTH_KEY, **IDENTITY)["snapshot"])

        (saved / "dani.db").write_bytes(b"tampered")
        with self.assertRaisesRegex(snapshot.SnapshotError, "BACKUP_SIZE_MISMATCH|BACKUP_SHA256_MISMATCH"):
            snapshot.verify(saved, AUTH_KEY, expected_identity=IDENTITY)

        saved = Path(snapshot.create(source, self.root / "snapshots",
                                     auth_key=AUTH_KEY, **IDENTITY)["snapshot"])
        manifest = json.loads((saved / "manifest.json").read_text(encoding="utf-8"))
        manifest["status"] = "INCOMPLETE"
        (saved / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaisesRegex(snapshot.SnapshotError, "SNAPSHOT_NOT_COMPLETE"):
            snapshot.verify(saved, AUTH_KEY, expected_identity=IDENTITY)

        saved = Path(snapshot.create(source, self.root / "snapshots",
                                     auth_key=AUTH_KEY, **IDENTITY)["snapshot"])
        manifest_path = saved / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["provenance"]["device_id"] = "FORGED-DEVICE"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaisesRegex(snapshot.SnapshotError,
                                    "MANIFEST_SIGNATURE_MISMATCH"):
            snapshot.verify(saved, AUTH_KEY, expected_identity=IDENTITY)

        saved = Path(snapshot.create(source, self.root / "snapshots",
                                     auth_key=AUTH_KEY, **IDENTITY)["snapshot"])
        with self.assertRaisesRegex(snapshot.SnapshotError,
                                    "RECOVERY_IDENTITY_MISMATCH"):
            snapshot.verify(saved, b"a-different-recovery-key-with-32-byte-minimum", expected_identity=IDENTITY)

    def test_traversal_and_invalid_identity_fail_closed(self):
        source = self.root / "dani.db"
        make_database(source).close()
        saved = Path(snapshot.create(source, self.root / "snapshots",
                                     auth_key=AUTH_KEY, **IDENTITY)["snapshot"])
        manifest_path = saved / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["files"][0]["relative_path"] = "../dani.db"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaisesRegex(snapshot.SnapshotError, "MANIFEST_SIGNATURE_MISMATCH"):
            snapshot.verify(saved, AUTH_KEY, expected_identity=IDENTITY)

        with self.assertRaisesRegex(snapshot.SnapshotError, "OWNER_SID_INVALID"):
            snapshot.create(
                source,
                self.root / "other",
                device_id=IDENTITY["device_id"],
                owner_sid="not-a-sid",
                source_git_sha=IDENTITY["source_git_sha"],
                auth_key=AUTH_KEY,
            )

    def test_incomplete_staging_is_never_accepted(self):
        incomplete = self.root / "V101_INCOMPLETE_power_loss"
        incomplete.mkdir()
        (incomplete / "dani.db").write_bytes(b"partial")
        with self.assertRaisesRegex(snapshot.SnapshotError, "MANIFEST_MISSING_OR_OVERSIZED"):
            snapshot.verify(incomplete, AUTH_KEY, expected_identity=IDENTITY)


    def test_expected_target_identity_fails_closed_even_with_valid_hmac(self):
        source = self.root / "dani.db"
        make_database(source).close()
        saved = Path(snapshot.create(source, self.root / "snapshots",
                                     auth_key=AUTH_KEY, **IDENTITY)["snapshot"])
        for index, changes in enumerate((
            {"device_id": "OTHER-DEVICE"},
            {"owner_sid": "S-1-5-21-1000-2000-3000-1002"},
            {"source_git_sha": "f" * 40},
        )):
            wrong = {**IDENTITY, **changes}
            destination = self.root / ("wrong_device_" + str(index))
            with self.assertRaisesRegex(snapshot.SnapshotError,
                                        "SNAPSHOT_TARGET_IDENTITY_MISMATCH"):
                snapshot.verify(saved, AUTH_KEY, expected_identity=wrong)
            with self.assertRaisesRegex(snapshot.SnapshotError,
                                        "SNAPSHOT_TARGET_IDENTITY_MISMATCH"):
                snapshot.restore_drill(saved, destination, AUTH_KEY,
                                       expected_identity=wrong)
            self.assertFalse(destination.exists())

    def test_missing_identity_or_re_signed_other_device_fails_closed(self):
        source = self.root / "dani.db"
        make_database(source).close()
        saved = Path(snapshot.create(source, self.root / "snapshots",
                                     auth_key=AUTH_KEY, **IDENTITY)["snapshot"])
        with self.assertRaises(TypeError):
            snapshot.verify(saved, AUTH_KEY)
        with self.assertRaisesRegex(snapshot.SnapshotError,
                                    "EXPECTED_TARGET_IDENTITY_REQUIRED"):
            snapshot.verify(saved, AUTH_KEY, expected_identity={})
        manifest_path = saved / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest.pop("auth")
        manifest["provenance"]["device_id"] = "SECOND-DEVICE"
        snapshot.sign_manifest(manifest, AUTH_KEY)
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaisesRegex(snapshot.SnapshotError,
                                    "SNAPSHOT_TARGET_IDENTITY_MISMATCH"):
            snapshot.verify(saved, AUTH_KEY, expected_identity=IDENTITY)

if __name__ == "__main__":
    unittest.main()
