import asyncio
import os
import socket
import tempfile
import time
import unittest
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import patch

from danidin.browser import Netz, _Unavailable, _safe_destination, _validate_action, sanitized_document
from danidin.config import Settings
from danidin.network import SourceFetcher, _PinnedHTTPSConnection, _document, _https_get, _public_addresses
from danidin.policy import Policy, PolicyError
from danidin.storage import Store, uid


def public_dns(*args, **kwargs):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]


class IsolatedData(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.settings = Settings(Path(self.temporary.name), headed=False)
        self.store = Store(self.settings)
        self.policy = Policy(self.store, self.settings)

    def tearDown(self):
        self.temporary.cleanup()

    def source(self, url="fixture://sample.html", domain="fixture"):
        source = {"id": uid(), "url": url, "domain": domain, "allowed": 1}
        self.store.execute("INSERT INTO sources (id,url,domain,allowed,license,terms_checked_at) VALUES (?,?,?,?,?,?)", (source["id"], url, domain, 1, "test", time.time()))
        return source

    def lease(self, source):
        return self.policy.grant("test", ["source.fetch"], {"source_ids": [source["id"]]}, ttl=120)


class NetworkTests(IsolatedData):
    def test_fixture_fetch_has_real_title_text_and_size_limit(self):
        source = self.source()
        path = self.settings.fixtures_dir / "sample.html"
        path.write_text("<title>Local evidence</title><p>actual facts</p><script>hidden payload</script>")
        result = SourceFetcher(self.store, self.settings, self.policy).fetch(source, self.lease(source), "test")
        self.assertEqual(result["title"], "Local evidence")
        self.assertIn("actual facts", result["text"])
        self.assertNotIn("hidden payload", result["text"])
        self.assertTrue(self.store.one("SELECT last_fetch_at FROM sources WHERE id=?", (source["id"],))["last_fetch_at"])
        path.write_bytes(b"x" * (self.settings.max_bytes + 1))
        with self.assertRaisesRegex(PolicyError, "size limit"):
            SourceFetcher(self.store, self.settings, self.policy).fetch(source, self.lease(source), "test")

    def test_fixture_path_and_lease_are_checked(self):
        source = self.source()
        (self.settings.fixtures_dir / "sample.html").write_text("hello")
        fetcher, lease = SourceFetcher(self.store, self.settings, self.policy), self.lease(source)
        with self.assertRaises(PolicyError):
            fetcher.fetch({**source, "url": "fixture://../secret"}, lease, "test")
        other = self.source("fixture://other.txt")
        with self.assertRaisesRegex(PolicyError, "outside lease"):
            fetcher.fetch(other, lease, "test")
        self.policy.revoke(lease["id"])
        with self.assertRaises(PolicyError):
            fetcher.fetch(source, lease, "test")

    def test_fixture_symlink_escape_rejected(self):
        outside = Path(self.temporary.name) / "secret.txt"
        outside.write_text("private")
        (self.settings.fixtures_dir / "escape.txt").symlink_to(outside)
        source = self.source("fixture://escape.txt")
        with self.assertRaises(PolicyError):
            SourceFetcher(self.store, self.settings, self.policy).fetch(source, self.lease(source), "test")

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO test is POSIX only")
    def test_fixture_fifo_is_rejected_without_blocking(self):
        os.mkfifo(self.settings.fixtures_dir / "fifo.txt")
        source = self.source("fixture://fifo.txt")
        with self.assertRaisesRegex(PolicyError, "regular file"):
            SourceFetcher(self.store, self.settings, self.policy).fetch(source, self.lease(source), "test")

    def test_dns_rejects_private_mixed_and_mapped_answers(self):
        for address in ("127.0.0.1", "169.254.169.254", "10.0.0.1", "::1", "::ffff:93.184.216.34", "224.0.0.1"):
            answers = public_dns() + [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 443))]
            with self.subTest(address=address), patch("danidin.network.socket.getaddrinfo", return_value=answers), self.assertRaises(PolicyError):
                _public_addresses("example.com")

    def test_socket_is_pinned_and_tls_uses_original_hostname(self):
        connection = _PinnedHTTPSConnection("example.com", "93.184.216.34", 12)
        with patch("danidin.network.socket.create_connection") as create, patch.object(connection._context, "wrap_socket") as wrap:
            connection.connect()
            create.assert_called_once_with(("93.184.216.34", 443), timeout=12)
            wrap.assert_called_once_with(create.return_value, server_hostname="example.com")
            self.assertTrue(connection._context.check_hostname)
            self.assertEqual(connection._context.verify_mode, 2)

    def test_robots_denial_and_redirects_fail_closed(self):
        source = self.source("https://example.com/facts", "example.com")
        for destination, regex in (("https://evil.example/facts", "exact allowlisted"), ("/private", "robots")):
            fetcher = SourceFetcher(self.store, self.settings, self.policy)
            replies = [(200, {"content-type": "text/plain"}, b"User-agent: *\nDisallow: /private\n"), (302, {"location": destination}, b"")]
            with self.subTest(destination=destination), patch("danidin.network.socket.getaddrinfo", side_effect=public_dns), patch("danidin.network._https_get", side_effect=replies) as get, patch.object(fetcher, "_throttle"), self.assertRaisesRegex(PolicyError, regex):
                fetcher.fetch(source, self.lease(source), "test")
            self.assertEqual(get.call_count, 2)

    def test_robots_403_and_binary_documents_not_verified(self):
        source = self.source("https://example.com/facts", "example.com")
        fetcher = SourceFetcher(self.store, self.settings, self.policy)
        with patch("danidin.network.socket.getaddrinfo", side_effect=public_dns), patch("danidin.network._https_get", return_value=(403, {}, b"")), patch.object(fetcher, "_throttle"), self.assertRaisesRegex(PolicyError, "Robots"):
            fetcher.fetch(source, self.lease(source), "test")
        with self.assertRaisesRegex(PolicyError, "textual"):
            _document("https://example.com", b"binary", "application/octet-stream")

    def test_throttle_honors_domain_wait(self):
        fetcher = SourceFetcher(self.store, self.settings, self.policy)
        with patch("danidin.network.time.monotonic", side_effect=[100, 100, 100.25, 101]), patch("danidin.network.time.sleep") as sleep:
            fetcher._throttle("example.com")
            fetcher._throttle("example.com")
            sleep.assert_called_once_with(.75)

    def test_overall_deadline_rejects_rate_limit_wait(self):
        source = self.source("https://example.com/facts", "example.com")
        fetcher = SourceFetcher(self.store, self.settings, self.policy)
        fetcher._next["example.com"] = time.monotonic() + self.settings.job_timeout + 1
        with self.assertRaisesRegex(PolicyError, "deadline"):
            fetcher.fetch(source, self.lease(source), "test")

    def test_dns_timeout_does_not_block_caller(self):
        # Synchronize a deliberately held resolver with an Event, then release
        # it in finally. The timeout assertion measures only the caller.
        import threading
        released = threading.Event()
        def blocked(*args, **kwargs):
            released.wait(2)
            return public_dns()
        try:
            started = time.monotonic()
            with patch("danidin.network.socket.getaddrinfo", side_effect=blocked), self.assertRaisesRegex(PolicyError, "deadline"):
                _public_addresses("example.com", timeout=.02)
            self.assertLess(time.monotonic() - started, 1)
        finally:
            released.set()

    def test_transport_rejects_oversized_and_compressed_responses(self):
        for headers in ([('Content-Length', '2049')], [('Content-Encoding', 'gzip')]):
            with self.subTest(headers=headers), patch("danidin.network.socket.getaddrinfo", side_effect=public_dns), patch("danidin.network._PinnedHTTPSConnection") as connection, self.assertRaises(PolicyError):
                connection.return_value.getresponse.return_value.getheaders.return_value = headers
                _https_get("https://example.com/", "example.com", 2048)


class BrowserSafetyTests(IsolatedData):
    def test_static_document_removes_executable_and_remote_markup(self):
        raw = b'<h1>Evidence</h1><script>fetch("https://evil.test/")</script><img src="https://evil.test/pixel"><iframe src="http://localhost"></iframe><form action="/publish"><input id="inside"></form><input id="plain"><a id="good" href="/facts">Facts</a><a href="/delete-account">Danger</a>'
        document = _document("https://example.com/research", raw, "text/html")
        with patch("danidin.network.socket.getaddrinfo", side_effect=public_dns):
            rendered = sanitized_document(document, "example.com")
        self.assertNotIn("<script", rendered)
        self.assertNotIn("<iframe", rendered)
        self.assertNotIn("evil.test", rendered)
        self.assertNotIn("<form", rendered)
        self.assertIn('data-dani-form="true"', rendered)
        self.assertIn('href="https://example.com/facts"', rendered)
        self.assertIn('data-dani-blocked="true"', rendered)
        self.assertIn("form-action 'none'", rendered)

    def test_unsupported_actions_are_rejected_before_browser_or_network(self):
        netz = Netz(self.store, self.settings, self.policy)
        for action in ("publish", "send", "submit", "delete", "payment", "upload", "command"):
            with self.subTest(action=action), self.assertRaises(PolicyError):
                asyncio.run(netz.dry_run("nonexistent", {"type": action}))
        for href in ("/delete-account", "https://evil.test/facts", "http://example.com", "javascript:alert(1)"):
            with self.subTest(href=href), patch("danidin.network.socket.getaddrinfo", side_effect=public_dns), self.assertRaises(PolicyError):
                _safe_destination("https://example.com/", href, "example.com")
        with self.assertRaises(PolicyError):
            _validate_action({"type": "fill", "selector": "#x", "value": "x", "submit": True})

    def test_absent_browser_returns_unavailable_without_fake_evidence(self):
        source = self.source()
        netz = Netz(self.store, self.settings, self.policy)
        @asynccontextmanager
        async def unavailable():
            raise _Unavailable("Chromium absent (controlled test)")
            yield
        with patch.object(netz, "_session", unavailable):
            result = asyncio.run(netz.dry_run(source["id"]))
        self.assertFalse(result["available"])
        self.assertEqual(result["capability"], "UNAVAILABLE")
        self.assertEqual(result["evidence"], [])
        self.assertEqual(self.store.all("SELECT * FROM evidence"), [])

    def test_no_missing_pending_rejected_expired_or_wrong_approval_can_execute(self):
        netz = Netz(self.store, self.settings, self.policy)
        with self.assertRaises(PolicyError):
            asyncio.run(netz.execute("missing"))
        for status, expires, action_type in (("PENDING", time.time()+60, "browser.fill"), ("REJECTED", time.time()+60, "browser.click"), ("APPROVED", time.time()-1, "browser.click"), ("APPROVED", time.time()+60, "report.export")):
            approval = uid()
            self.store.execute("INSERT INTO approvals (id,status,expires_at,action_type,preview_json) VALUES (?,?,?,?,?)", (approval, status, expires, action_type, "{}"))
            with self.subTest(status=status, action=action_type), self.assertRaises(PolicyError):
                asyncio.run(netz.execute(approval))


@unittest.skipUnless(os.environ.get("DANI_TEST_BROWSER") == "1", "Real Chromium integration is opt-in: DANI_TEST_BROWSER=1")
class RealBrowserTests(IsolatedData):
    def setUp(self):
        super().setUp()
        self.source_row = self.source()
        self.fixture = self.settings.fixtures_dir / "sample.html"
        self.fixture.write_text('<h1>Real Chromium evidence</h1><p>Offline fixture</p><input id="note"><form><input id="form-field"><button id="send">Send</button></form><a id="next" href="next.html">Next research page</a>')
        (self.settings.fixtures_dir / "next.html").write_text('<h1>Next actual document</h1>')
        self.netz = Netz(self.store, self.settings, self.policy)

    def available(self, result):
        if not result["available"]:
            self.skipTest("Real Chromium unavailable: " + result["reason"])
        return result

    def approve(self, result):
        self.store.execute("UPDATE approvals SET status='APPROVED',decided_at=? WHERE id=?", (time.time(), result["approval_id"]))

    def test_actual_screenshot_trace_and_approved_fill_replay_denied(self):
        preview = self.available(asyncio.run(self.netz.dry_run(self.source_row["id"], {"type": "fill", "selector": "#note", "value": "approved local text"})))
        self.assertEqual({x["kind"] for x in preview["evidence"]}, {"browser.dom", "browser.screenshot", "browser.trace"})
        png = next(x for x in preview["evidence"] if x["kind"] == "browser.screenshot")
        self.assertTrue((self.settings.evidence_dir / png["path"]).read_bytes().startswith(b"\x89PNG"))
        trace = next(x for x in preview["evidence"] if x["kind"] == "browser.trace")
        self.assertTrue((self.settings.evidence_dir / trace["path"]).read_bytes().startswith(b"PK"))
        with self.assertRaises(PolicyError):
            asyncio.run(self.netz.execute(preview["approval_id"]))
        self.approve(preview)
        executed = asyncio.run(self.netz.execute(preview["approval_id"]))
        self.assertEqual(executed["operation"], "isolated_document_text_fill")
        with self.assertRaises(PolicyError):
            asyncio.run(self.netz.execute(preview["approval_id"]))
        self.assertTrue(self.store.verify_evidence()["ok"])

    def test_actual_changed_dom_denies_approval_and_native_link_follow(self):
        preview = self.available(asyncio.run(self.netz.dry_run(self.source_row["id"], {"type": "fill", "selector": "#note", "value": "x"})))
        self.approve(preview)
        self.fixture.write_text('<h1>Changed document</h1><input id="note">')
        with self.assertRaisesRegex(PolicyError, "changed"):
            asyncio.run(self.netz.execute(preview["approval_id"]))
        self.fixture.write_text('<h1>Research</h1><a id="next" href="next.html">Next research page</a>')
        follow = self.available(asyncio.run(self.netz.dry_run(self.source_row["id"], {"type": "click", "selector": "#next"})))
        self.approve(follow)
        executed = asyncio.run(self.netz.execute(follow["approval_id"]))
        self.assertEqual(executed["url"], "fixture://next.html")
        self.assertEqual(executed["operation"], "approved_native_link_follow")

    def test_actual_form_fill_never_supported(self):
        self.available(asyncio.run(self.netz.dry_run(self.source_row["id"])))
        with self.assertRaisesRegex(PolicyError, "non-form"):
            asyncio.run(self.netz.dry_run(self.source_row["id"], {"type": "fill", "selector": "#form-field", "value": "never sent"}))


if __name__ == "__main__":
    unittest.main()
