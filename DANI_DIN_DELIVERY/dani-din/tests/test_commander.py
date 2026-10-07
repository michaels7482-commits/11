"""Real owner approval gates, atomic file writes and bounded local commands."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from danidin.commander import DesktopCommander
from danidin.config import Settings
from danidin.policy import PolicyError
from danidin.storage import Store, canonical_json, now


class CommanderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = Settings(data_dir=Path(self.temp.name) / "data", models=())
        self.store = Store(self.settings)
        self.commander = DesktopCommander(self.store, self.settings)
        self.root = self.commander.root

    def approve(self, preview):
        # Represents the same persisted owner decision the authenticated API writes.
        self.store.execute("UPDATE approvals SET status='APPROVED',decided_at=? WHERE id=? AND status='PENDING'",
                           (now(), preview["id"]))
        return preview["id"]

    def test_python_command_preserves_the_active_virtual_environment(self):
        preview=self.commander.preview_command(["python","-c","import sys;print(sys.prefix)"])
        receipt=self.commander.execute(self.approve(preview))
        self.assertTrue(receipt["ok"])
        self.assertEqual(receipt["stdout"].strip(),sys.prefix)

    def test_text_files_search_and_private_paths_are_guarded(self):
        (self.root / "notes.txt").write_text("Research one\nBattery two\n", encoding="utf-8")
        (self.root / ".env").write_text("SECRET=do-not-show", encoding="utf-8")
        result = self.commander.read_file("notes.txt")
        self.assertEqual(result["sha256"], hashlib.sha256(b"Research one\nBattery two\n").hexdigest())
        self.assertEqual([row["name"] for row in self.commander.list_files()["items"]], ["notes.txt"])
        search = self.commander.search("battery")
        self.assertEqual(search["matches"], [{"path": "notes.txt", "line": 2, "text": "Battery two"}])
        for path in ("../access.token", ".env", "/etc/passwd", "C:\\Windows\\file", "lease.key", ".ssh/id_rsa"):
            with self.subTest(path=path):
                with self.assertRaises(PolicyError):
                    self.commander.read_file(path)
                with self.assertRaises(PolicyError):
                    self.commander.preview_write(path, "changed")

    def test_write_is_a_preview_until_owner_approves_and_can_be_undone_with_new_approval(self):
        path = self.root / "note.txt"
        path.write_text("original\n", encoding="utf-8")
        preview = self.commander.preview_write("note.txt", "updated\n")
        self.assertEqual(path.read_text(), "original\n")
        self.assertIn("-original", preview["preview"]["diff"])
        with self.assertRaises(PolicyError):
            self.commander.execute(preview["id"])
        receipt = self.commander.execute(self.approve(preview))
        self.assertTrue(receipt["ok"])
        self.assertEqual(receipt["sha256"], hashlib.sha256(b"updated\n").hexdigest())
        self.assertEqual(path.read_text(), "updated\n")
        with self.assertRaises(PolicyError):
            self.commander.execute(preview["id"])
        undo = self.commander.undo_write(preview["id"])
        self.assertEqual(undo["status"], "PENDING")
        self.assertEqual(path.read_text(), "updated\n")
        self.commander.execute(self.approve(undo))
        self.assertEqual(path.read_text(), "original\n")
        self.assertTrue(self.store.verify_evidence()["ok"])
        self.assertTrue(self.store.verify_events()["ok"])

    def test_changed_file_stale_expected_hash_and_tampered_preview_are_rejected(self):
        path = self.root / "note.txt"
        path.write_text("original", encoding="utf-8")
        preview = self.commander.preview_write("note.txt", "updated")
        path.write_text("other editor", encoding="utf-8")
        with self.assertRaises(PolicyError):
            self.commander.execute(self.approve(preview))
        self.assertEqual(path.read_text(), "other editor")
        with self.assertRaises(PolicyError):
            self.commander.preview_write("note.txt", "updated", expected_sha256=preview["preview"]["before_sha256"])
        fresh = self.commander.preview_write("note.txt", "approved content")
        altered = dict(fresh["preview"])
        altered["content"] = "tampered"
        altered["after_sha256"] = hashlib.sha256(b"tampered").hexdigest()
        self.store.execute("UPDATE approvals SET preview_json=? WHERE id=?", (canonical_json(altered), fresh["id"]))
        with self.assertRaises(PolicyError):
            self.commander.execute(self.approve(fresh))
        self.assertEqual(path.read_text(), "other editor")

    def test_new_file_expiry_and_missing_directory(self):
        preview = self.commander.preview_write("new.txt", "new content")
        self.approve(preview)
        self.store.execute("UPDATE approvals SET expires_at=0 WHERE id=?", (preview["id"],))
        with self.assertRaises(PolicyError):
            self.commander.execute(preview["id"])
        self.assertFalse((self.root / "new.txt").exists())
        with self.assertRaises(PolicyError):
            self.commander.preview_write("missing/child.txt", "new content")
        accepted = self.commander.preview_write("new.txt", "new content")
        self.commander.execute(self.approve(accepted))
        with self.assertRaises(PolicyError):
            self.commander.undo_write(accepted["id"])

    @unittest.skipUnless(os.name == "posix", "Requires local POSIX symlink and hardlink support")
    def test_symlink_and_hardlink_cannot_read_or_overwrite_outside_workspace(self):
        outside = Path(self.temp.name) / "outside.txt"
        outside.write_text("private outside", encoding="utf-8")
        (self.root / "escape.txt").symlink_to(outside)
        os.link(outside, self.root / "hardlink.txt")
        for relative in ("escape.txt", "hardlink.txt"):
            with self.assertRaises(PolicyError):
                self.commander.read_file(relative)
            with self.assertRaises(PolicyError):
                self.commander.preview_write(relative, "should not write")
        self.assertEqual(outside.read_text(), "private outside")
        (self.root / "safe").mkdir()
        (self.root / "safe" / "note.txt").write_text("before", encoding="utf-8")
        preview = self.commander.preview_write("safe/note.txt", "after")
        (self.root / "safe" / "note.txt").unlink()
        (self.root / "safe").rmdir()
        (self.root / "safe").symlink_to(outside.parent, target_is_directory=True)
        with self.assertRaises(PolicyError):
            self.commander.execute(self.approve(preview))
        self.assertFalse((outside.parent / "note.txt").exists())

    def test_command_requires_approval_and_receipt_contains_real_output_without_env_token(self):
        code = "import os; print('real-local-result'); print(os.environ.get('DANI_TEST_SECRET','absent')); print(os.environ.get('DANI_DATA_DIR','absent'))"
        old_secret = os.environ.get("DANI_TEST_SECRET")
        os.environ["DANI_TEST_SECRET"] = "never-inherit-this-secret"
        self.addCleanup(self._restore_env, "DANI_TEST_SECRET", old_secret)
        preview = self.commander.preview_command([sys.executable, "-c", code])
        self.assertFalse(preview["executed"])
        self.assertFalse(preview["preview"]["os_sandbox"])
        self.assertIn("without an OS sandbox", preview["preview"]["risk"])
        with self.assertRaises(PolicyError):
            self.commander.execute(preview["id"])
        receipt = self.commander.execute(self.approve(preview))
        self.assertTrue(receipt["ok"])
        self.assertEqual(receipt["exit_code"], 0)
        self.assertEqual(receipt["stdout"], "real-local-result\nabsent\nabsent\n")
        self.assertEqual(receipt["stdout_sha256"], hashlib.sha256(receipt["stdout"].encode()).hexdigest())
        with self.assertRaises(PolicyError):
            self.commander.execute(preview["id"])
        self.assertTrue(self.store.verify_evidence()["ok"])

    @staticmethod
    def _restore_env(name, previous):
        if previous is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = previous

    def test_command_failure_timeout_and_output_bound_are_honest(self):
        bad = self.commander.preview_command([sys.executable, "-c", "import sys; sys.stderr.write('actual failure'); sys.exit(7)"])
        failed = self.commander.execute(self.approve(bad))
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["exit_code"], 7)
        self.assertEqual(failed["stderr"], "actual failure")
        self.assertEqual(self.store.one("SELECT status FROM approvals WHERE id=?", (bad["id"],))["status"], "FAILED")
        self.commander.TIMEOUT = 0.1
        slow = self.commander.preview_command([sys.executable, "-c", "import time; time.sleep(2)"])
        timed_out = self.commander.execute(self.approve(slow))
        self.assertFalse(timed_out["ok"])
        self.assertTrue(timed_out["timed_out"])
        self.commander.TIMEOUT = 30
        large = self.commander.preview_command([sys.executable, "-c", "import sys; sys.stdout.write('x'*200000); sys.stdout.flush()"])
        truncated = self.commander.execute(self.approve(large))
        self.assertFalse(truncated["ok"])
        self.assertTrue(truncated["output_truncated"])
        self.assertLessEqual(truncated["stdout_bytes"] + truncated["stderr_bytes"], self.commander.MAX_OUTPUT)

    def test_binary_oversized_files_and_invalid_command_are_rejected(self):
        (self.root / "binary.bin").write_bytes(b"\x00binary")
        with self.assertRaises(PolicyError):
            self.commander.read_file("binary.bin")
        self.commander.max_bytes = 100
        (self.root / "large.txt").write_bytes(b"x" * 101)
        with self.assertRaises(PolicyError):
            self.commander.read_file("large.txt")
        with self.assertRaises(ValueError):
            self.commander.preview_write("large.txt", "x" * 101)
        with self.assertRaises(ValueError):
            self.commander.preview_command([])
        with self.assertRaises(PolicyError):
            self.commander.preview_command(["danidin-executable-that-does-not-exist"])
        with self.assertRaises(PolicyError):
            self.commander.preview_command([sys.executable], cwd="../")


if __name__ == "__main__":
    unittest.main()
