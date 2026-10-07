"""Security and persistence guarantees exercised without network services."""

import sqlite3
import tempfile
import time
import unittest
from pathlib import Path

from danidin.config import Settings
from danidin.policy import Policy, PolicyError, assert_public_url, safe_path
from danidin.storage import Store


class PolicyStorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = Settings(data_dir=Path(self.temp.name), models=(), embedding_model="")
        self.settings.ensure()
        self.store = Store(self.settings)
        self.policy = Policy(self.store, self.settings)

    def test_lease_is_bound_to_subject_capability_and_source(self):
        lease = self.policy.grant(
            "scout-a", ["source.fetch"], {"source_ids": ["approved-source"]}
        )
        self.policy.check(lease["id"], "scout-a", "source.fetch", "approved-source")
        for subject, capability, target in (
            ("scout-b", "source.fetch", "approved-source"),
            ("scout-a", "browser.navigate", "approved-source"),
            ("scout-a", "source.fetch", "unapproved-source"),
        ):
            with self.subTest(subject=subject, capability=capability, target=target):
                with self.assertRaises(PolicyError):
                    self.policy.check(lease["id"], subject, capability, target)

    def test_revoked_lease_stays_revoked_after_restart(self):
        lease = self.policy.grant("scout", ["source.fetch"], {"source_ids": ["s"]})
        self.policy.revoke(lease["id"])
        restarted = Policy(Store(self.settings), self.settings)
        with self.assertRaises(PolicyError):
            restarted.check(lease["id"], "scout", "source.fetch", "s")

    def test_expired_lease_does_not_authorize_a_fetch(self):
        lease = self.policy.grant(
            "scout", ["source.fetch"], {"source_ids": ["s"]}, ttl=0.02
        )
        time.sleep(0.04)
        with self.assertRaises(PolicyError):
            self.policy.check(lease["id"], "scout", "source.fetch", "s")

    def test_lease_scope_tampering_cannot_add_authority(self):
        lease = self.policy.grant("scout", ["source.fetch"], {"source_ids": ["s"]})
        self.store.execute(
            "UPDATE leases SET scope_json = ? WHERE id = ?",
            ('{"source_ids":["s","victim"]}', lease["id"]),
        )
        with self.assertRaises(PolicyError):
            self.policy.check(lease["id"], "scout", "source.fetch", "victim")

    def test_safe_path_rejects_traversal_absolute_paths_and_symlink_escape(self):
        base = self.settings.data_dir / "private"
        base.mkdir()
        destination = safe_path(base, "reports/result.txt")
        self.assertTrue(destination.is_relative_to(base.resolve()))
        for name in ("../secret", "/tmp/secret", "a/../../secret"):
            with self.subTest(name=name):
                with self.assertRaises((PolicyError, ValueError)):
                    safe_path(base, name)
        outside = self.settings.data_dir / "outside"
        outside.mkdir()
        (base / "link").symlink_to(outside, target_is_directory=True)
        with self.assertRaises((PolicyError, ValueError)):
            safe_path(base, "link/secret")

    def test_network_policy_blocks_credential_and_local_network_targets(self):
        invalid = (
            "http://example.com/",
            "https://user:password@example.com/",
            "https://example.com:22/",
            "https://127.0.0.1/",
            "https://10.10.0.2/",
            "https://169.254.169.254/latest/meta-data/",
            "https://[::1]/",
            "https://[::ffff:127.0.0.1]/",
            "https://localhost/",
            "file:///etc/passwd",
        )
        for url in invalid:
            with self.subTest(url=url):
                with self.assertRaises(PolicyError):
                    assert_public_url(url)

    def test_audit_history_cannot_be_updated_or_deleted(self):
        event = self.store.event("test.started", {"value": "original"}, "trace-1")
        for query in (
            "UPDATE events SET payload_json = '{}' WHERE id = ?",
            "DELETE FROM events WHERE id = ?",
        ):
            with self.subTest(query=query):
                with self.assertRaises(sqlite3.DatabaseError):
                    self.store.execute(query, (event["id"],))
        self.assertTrue(self.store.verify_events()["ok"])
        row = self.store.one("SELECT * FROM events WHERE id = ?", (event["id"],))
        self.assertIn("original", row["payload_json"])

    def test_audit_chain_detects_disk_tampering_after_trigger_bypass(self):
        self.store.event("test.one", {"value": 1})
        self.store.event("test.two", {"value": 2})
        self.assertTrue(self.store.verify_events()["ok"])
        # A process with database-file write access can bypass SQLite triggers.
        # Verification must still report the resulting integrity failure.
        with self.store.connect() as conn:
            triggers = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name='events'"
            ).fetchall()
            for row in triggers:
                name = row[0].replace('"', '""')
                conn.execute(f'DROP TRIGGER "{name}"')
            conn.execute("UPDATE events SET payload_json='{}' WHERE id=1")
        self.assertFalse(self.store.verify_events()["ok"])

    def test_evidence_integrity_detects_missing_or_corrupt_content(self):
        evidence = self.store.put_evidence(b"original evidence", "test", "trace")
        self.assertTrue(self.store.verify_evidence()["ok"])
        path = Path(evidence["path"])
        if not path.is_absolute():
            path = self.settings.evidence_dir / path
        path.write_bytes(b"replaced evidence")
        self.assertFalse(self.store.verify_evidence()["ok"])
        path.unlink()
        self.assertFalse(self.store.verify_evidence()["ok"])


if __name__ == "__main__":
    unittest.main()
