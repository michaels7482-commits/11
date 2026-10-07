"""Isolation, authorization and real Chromium readback for the standalone browser."""
from __future__ import annotations

import asyncio
import hashlib
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from danidin.config import Settings
from danidin.governance import Permissions
from danidin.policy import Policy, PolicyError
from danidin.storage import Store, uid
from danidin.truth import TruthLedger


class IndependentBrowserTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.settings = Settings(Path(self.temporary.name), headed=False)
        self.store = Store(self.settings)
        self.policy = Policy(self.store, self.settings)
        self.permissions = Permissions(self.store)
        self.truth = TruthLedger(self.store)
        try:
            self.module = importlib.import_module("danidin.independent_browser")
        except ModuleNotFoundError:
            self.module = None
        self.assertIsNotNone(self.module, "Standalone isolated browser capability is missing")
        self.browser = self.module.IndependentBrowser(self.store, self.settings, self.policy,
                                                      self.permissions, self.truth)

    def tearDown(self):
        self.temporary.cleanup()

    def source(self, url="fixture://independent.html"):
        identity = uid()
        self.store.execute("INSERT INTO sources(id,url,domain,allowed,license,terms_checked_at) VALUES(?,?,?,?,?,?)",
                           (identity, url, "fixture", 1, "user-authored", time.time()))
        (self.settings.fixtures_dir / "independent.html").write_text(
            '<title>Actual independent evidence</title><h1>Actual user data</h1>'
            '<script>document.body.textContent="COMPROMISED"</script>'
            '<img src="https://evil.example/track"><form action="/send">'
            '<input type="password" name="private"></form>', encoding="utf-8")
        return identity

    def authority(self, source_id):
        lease = self.policy.grant("master", ["browser.navigate"], {"domains": ["fixture"]})
        permission = self.permissions.grant("master", "browser.navigate", "fixture",
                                             expires_at=lease["expires_at"], reason="Explicit test owner capture")
        return lease, permission

    def test_missing_binary_is_unavailable_without_fake_browser_evidence(self):
        source = self.source()
        lease, _ = self.authority(source)
        with patch("danidin.independent_browser.chromium_executable", return_value=None):
            result = asyncio.run(self.browser.capture(source, lease["id"]))
        self.assertFalse(result["available"])
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertEqual(result["evidence"], [])
        self.assertEqual(result["receipt"]["status"], "UNAVAILABLE")
        self.assertIn("Chromium", result["reason"])
        self.assertFalse(result["launch_verified"])

    def test_status_does_not_claim_an_unexecuted_launch(self):
        result = self.browser.status()
        self.assertFalse(result["launch_verified"])
        self.assertEqual(result["mode"], "isolated_static_document")
        self.assertFalse(result["personal_browser_profiles"])
        self.assertFalse(result["authenticated_site_sessions"])

    def test_explicit_executable_configuration_is_absolute_and_never_silently_falls_back(self):
        from danidin import browser
        resolve = getattr(browser, "chromium_executable", None)
        self.assertIsNotNone(resolve, "Trusted Chromium executable override is missing")
        for value in ("chromium", "/missing/browser/chromium"):
            with self.subTest(value=value), patch.dict(os.environ, {"DANI_CHROMIUM_EXECUTABLE": value}):
                self.assertIsNone(resolve())

    def test_lease_without_permission_cannot_launch_or_delegate(self):
        source = self.source()
        lease = self.policy.grant("master", ["browser.navigate"], {"domains": ["fixture"]})
        before = self.store.one("SELECT count(*) AS n FROM leases")["n"]
        with self.assertRaisesRegex(PolicyError, "Permission denied"):
            asyncio.run(self.browser.capture(source, lease["id"]))
        self.assertEqual(self.store.one("SELECT count(*) AS n FROM leases")["n"], before)
        self.assertFalse((self.settings.data_dir / "browser-profile").exists())

    def test_permission_without_lease_cannot_launch(self):
        source = self.source()
        self.permissions.grant("master", "browser.navigate", "fixture", reason="Test")
        with self.assertRaisesRegex(PolicyError, "Lease"):
            asyncio.run(self.browser.capture(source, "missing"))

    def _assert_registered_authority_blocks(self, alias, state="TOMBSTONED"):
        from danidin.supersession import AuthorityItem, SupersessionRegistry
        source = self.source()
        lease, _ = self.authority(source)
        registry = SupersessionRegistry(store=self.store)
        key = {"id": source, "reference": "source:" + source, "url": "fixture://independent.html"}[alias]
        registry.put(AuthorityItem(key, state, 1))
        before = self.store.one("SELECT count(*) AS n FROM leases")["n"]
        with self.assertRaisesRegex(PolicyError, "Source authority is no longer active"):
            asyncio.run(self.browser.capture(source, lease["id"]))
        self.assertEqual(self.store.one("SELECT count(*) AS n FROM leases")["n"], before)
        self.assertFalse((self.settings.data_dir / "browser-profile").exists())

    def test_tombstoned_source_id_blocks_before_delegation(self):
        self._assert_registered_authority_blocks("id")

    def test_tombstoned_source_reference_blocks_before_delegation(self):
        self._assert_registered_authority_blocks("reference")

    def test_tombstoned_source_url_blocks_before_delegation(self):
        self._assert_registered_authority_blocks("url")

    def test_source_in_review_blocks_before_delegation(self):
        self._assert_registered_authority_blocks("id", "REVIEW")

    def test_source_retired_during_capture_cannot_receive_a_verified_receipt(self):
        if not self.browser.status()["executable_found"]:
            self.skipTest("Chromium absent: capture-time retirement requires a real browser")
        from danidin.supersession import AuthorityItem, SupersessionRegistry
        source = self.source()
        lease, _ = self.authority(source)
        registry = SupersessionRegistry(store=self.store)
        put_evidence = self.store.put_evidence
        def retire_after_first_capture(*args, **kwargs):
            result = put_evidence(*args, **kwargs)
            registry.put(AuthorityItem("source:" + source, "TOMBSTONED", 1))
            return result
        with patch.object(self.store, "put_evidence", side_effect=retire_after_first_capture), \
                self.assertRaisesRegex(PolicyError, "Source authority is no longer active"):
            asyncio.run(self.browser.capture(source, lease["id"]))
        receipts = self.store.all("SELECT status FROM receipts WHERE kind='independent_browser.capture'")
        self.assertEqual([row["status"] for row in receipts], ["FAILED"])
        self.assertTrue(all(row["revoked_at"] for row in self.store.all("SELECT * FROM leases WHERE subject='independent-browser'")))

    def test_source_retargeted_during_capture_cannot_receive_a_verified_receipt(self):
        if not self.browser.status()["executable_found"]:
            self.skipTest("Chromium absent: capture-time source retargeting requires a real browser")
        source = self.source()
        lease, _ = self.authority(source)
        put_evidence = self.store.put_evidence
        def retarget_after_first_capture(*args, **kwargs):
            result = put_evidence(*args, **kwargs)
            self.store.execute("UPDATE sources SET url='fixture://other.html' WHERE id=?", (source,))
            return result
        with patch.object(self.store, "put_evidence", side_effect=retarget_after_first_capture), \
                self.assertRaisesRegex(PolicyError, "Source changed during capture"):
            asyncio.run(self.browser.capture(source, lease["id"]))
        self.assertFalse(self.store.all("SELECT * FROM receipts WHERE kind='independent_browser.capture' AND status='VERIFIED'"))

    def test_revoked_source_and_arbitrary_url_are_rejected(self):
        source = self.source()
        lease, _ = self.authority(source)
        self.store.execute("UPDATE sources SET allowed=0 WHERE id=?", (source,))
        for identity in (source, "https://example.com", "fixture://independent.html"):
            with self.subTest(identity=identity), self.assertRaises(PolicyError):
                asyncio.run(self.browser.capture(identity, lease["id"]))

    def test_user_profile_and_traversal_paths_are_forbidden(self):
        for value in ("../Chrome", str(Path.home() / ".config/google-chrome"), "Default", "a/b", "a\\b", ".", ".."): 
            with self.subTest(value=value), self.assertRaises(PolicyError):
                self.module.profile_path(self.settings, value)

    def test_profile_symlink_is_forbidden_without_touching_destination(self):
        external = Path(self.temporary.name) / "personal-chrome"
        external.mkdir()
        marker = external / "Cookies"
        marker.write_text("private cookie marker")
        (self.settings.data_dir / "browser-profile").symlink_to(external, target_is_directory=True)
        with self.assertRaisesRegex(PolicyError, "symlink"):
            self.module.profile_path(self.settings, uid())
        self.assertEqual(marker.read_text(), "private cookie marker")

    def test_headed_requires_a_display_when_not_on_desktop(self):
        if os.name == "nt" or sys.platform == "darwin":
            self.skipTest("Windows/macOS display detection is not a Linux DISPLAY gate")
        source = self.source()
        lease, _ = self.authority(source)
        with patch.dict(os.environ, {"DISPLAY": "", "WAYLAND_DISPLAY": ""}):
            result = asyncio.run(self.browser.capture(source, lease["id"], headed=True))
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertIn("display", result["reason"].lower())
        self.assertFalse(result["launch_verified"])

    def test_hold_duration_is_bounded_and_headless_cannot_hold(self):
        source = self.source()
        lease, _ = self.authority(source)
        for duration in (-1, 61, True, 1.5):
            with self.subTest(duration=duration), self.assertRaises(PolicyError):
                asyncio.run(self.browser.capture(source, lease["id"], headed=True, hold_seconds=duration))
        with self.assertRaises(PolicyError):
            asyncio.run(self.browser.capture(source, lease["id"], headed=False, hold_seconds=1))

    def test_fixture_traversal_cannot_read_secrets(self):
        source = self.source("fixture://../access.token")
        lease, _ = self.authority(source)
        with self.assertRaises(PolicyError):
            asyncio.run(self.browser.capture(source, lease["id"]))
        self.assertFalse(self.store.all("SELECT * FROM evidence"))

    def test_profile_cleanup_failure_still_revokes_delegated_authority(self):
        source = self.source()
        lease, _ = self.authority(source)
        invalid_executable = self.settings.data_dir / "not-a-browser"
        invalid_executable.write_text("This is not an executable Chromium artifact")
        with patch.dict(os.environ, {"DANI_CHROMIUM_EXECUTABLE": str(invalid_executable)}), \
                patch("danidin.independent_browser.shutil.rmtree", side_effect=OSError("Fixture cleanup denied")), \
                self.assertRaises(OSError):
            asyncio.run(self.browser.capture(source, lease["id"]))
        child_leases = self.store.all("SELECT * FROM leases WHERE subject='independent-browser'")
        child_permissions = self.store.all("SELECT * FROM permissions WHERE principal='independent-browser'")
        self.assertTrue(child_leases)
        self.assertTrue(all(row["revoked_at"] for row in child_leases))
        self.assertTrue(all(row["revoked_at"] for row in child_permissions))

    def test_actual_fixture_has_screenshot_html_readback_and_verified_receipt(self):
        if not self.browser.status()["executable_found"]:
            self.skipTest("Chromium executable absent: real launch/readback remains UNAVAILABLE")
        source = self.source()
        lease, _ = self.authority(source)
        result = asyncio.run(self.browser.capture(source, lease["id"]))
        self.assertTrue(result["available"], result.get("reason"))
        self.assertTrue(result["launch_verified"])
        self.assertEqual(result["status"], "VERIFIED")
        self.assertEqual(result["title"], "Actual independent evidence")
        self.assertIn("Actual user data", result["readback"]["text"])
        kinds = {record["kind"]: record for record in result["evidence"]}
        self.assertEqual(set(kinds), {"independent_browser.dom", "independent_browser.screenshot", "independent_browser.readback"})
        dom = (self.settings.evidence_dir / kinds["independent_browser.dom"]["path"]).read_bytes()
        screenshot = (self.settings.evidence_dir / kinds["independent_browser.screenshot"]["path"]).read_bytes()
        self.assertTrue(screenshot.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertNotIn(b"COMPROMISED", dom)
        self.assertNotIn(b"<script", dom)
        self.assertNotIn(b"<img", dom)
        self.assertNotIn(b"<form", dom)
        self.assertNotIn(b'type="password"', dom)
        self.assertEqual(hashlib.sha256(dom).hexdigest(), result["readback"]["dom_sha256"])
        self.assertEqual(result["receipt"]["status"], "VERIFIED")
        self.assertTrue(all(check["passed"] for check in result["receipt"]["payload"]["checks"]))
        self.assertTrue(self.store.verify_evidence()["ok"])
        self.assertTrue(self.store.verify_events()["ok"])
        child_leases = self.store.all("SELECT * FROM leases WHERE subject='independent-browser'")
        self.assertTrue(child_leases)
        self.assertTrue(all(row["revoked_at"] and row["expires_at"] <= lease["expires_at"] for row in child_leases))
        self.assertFalse(list((self.settings.data_dir / "browser-profile").iterdir()))

    def test_launcher_status_works_from_an_independent_directory_without_printing_keys(self):
        script = Path(__file__).resolve().parents[1] / "scripts" / "independent_browser.py"
        completed = subprocess.run([sys.executable, str(script), "--data-dir", str(self.settings.data_dir), "--status"],
                                   cwd=self.temporary.name, capture_output=True, text=True, timeout=30)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        result = json.loads(completed.stdout)
        self.assertFalse(result["launch_verified"])
        self.assertNotIn(self.settings.token_path.read_text().strip(), completed.stdout + completed.stderr)
        self.assertNotIn(self.settings.secret_path.read_text().strip(), completed.stdout + completed.stderr)


if __name__ == "__main__":
    unittest.main()
