import asyncio
import json
import os
import stat
import tempfile
import time
import unittest
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import patch

from danidin.commander import DesktopCommander
from danidin.browser import Netz, SCHEMA as BROWSER_SCHEMA, _Unavailable
from danidin.config import Settings
from danidin.governance import Permissions
from danidin.hila import Hila
from danidin.knowledge import Knowledge, SCHEMA as KNOWLEDGE_SCHEMA
from danidin.memory import Memory
from danidin.native import NativeTools, SCHEMA as NATIVE_SCHEMA
from danidin.policy import Policy, PolicyError
from danidin.secrets import EnvSecretStore, SecretStore, SecretError, redact, MASK
from danidin.storage import Store, canonical_json, uid


class OfflineModel:
    async def embed(self, text):
        return {"available": False, "model": None, "vector": [], "errors": []}


class V101Data(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.settings = Settings(Path(self.temporary.name), headed=False)
        self.store = Store(self.settings)
        with self.store.connect() as connection:
            connection.executescript(KNOWLEDGE_SCHEMA + NATIVE_SCHEMA + BROWSER_SCHEMA)
        self.policy = Policy(self.store, self.settings)

    def tearDown(self):
        self.temporary.cleanup()


class KnowledgeTests(V101Data):
    def setUp(self):
        super().setUp()
        self.memory = Memory(self.store, OfflineModel())
        self.knowledge = Knowledge(self.store, self.memory)

    def test_real_scoped_lexical_chunks_preserve_kind_provenance_and_evidence(self):
        p1 = Hila(self.store).create_project("project 1")["id"]
        p2 = Hila(self.store).create_project("project 2")["id"]
        source = asyncio.run(self.knowledge.add("Owner plan", "local telescope observation " * 150, kind="HYPOTHESIS", provenance="Michael's hypothesis", project_id=p1, confidence=.4))
        asyncio.run(self.knowledge.add("Other project", "local telescope", project_id=p2))
        result = asyncio.run(self.knowledge.search("telescope", project_id=p1))
        self.assertGreater(len(source["chunks"]), 1)
        self.assertTrue(result["retrieval"]["lexical"])
        self.assertFalse(result["retrieval"]["semantic"])
        self.assertTrue(result["hits"])
        for item in result["hits"]:
            self.assertEqual(item["project_id"], p1)
            self.assertEqual(item["kind"], "HYPOTHESIS")
            self.assertEqual(item["provenance"], "Michael's hypothesis")
            self.assertTrue(item["citation"].startswith("knowledge:"))
            self.assertEqual(item["evidence"][0]["sha256"], source["sha256"])
        self.assertTrue(self.store.verify_evidence()["ok"])

    def test_supplemental_evidence_is_retained_on_every_retrieved_item(self):
        evidence = self.store.put_evidence(b"instrument record", "observed.instrument", "source")
        asyncio.run(self.knowledge.add("Observed instrument", "measurement calibration", kind="OBSERVED", provenance="instrument", evidence_id=evidence["id"]))
        hit = asyncio.run(self.knowledge.search("calibration"))["hits"][0]
        self.assertIn(evidence["id"], [item["id"] for item in hit["evidence"]])

    def test_knowledge_delete_removes_memory_and_fts_and_expiry_is_enforced(self):
        old = asyncio.run(self.knowledge.add("Old", "expired comet record", expires_at=time.time()-1))
        live = asyncio.run(self.knowledge.add("Live", "active comet record"))
        self.assertEqual({hit["document_id"] for hit in asyncio.run(self.knowledge.search("comet"))["hits"]}, {live["id"]})
        self.knowledge.delete(live["id"])
        self.assertEqual(asyncio.run(self.knowledge.search("comet"))["hits"], [])
        for chunk in live["chunks"]:
            self.assertIsNone(self.store.one("SELECT * FROM memories WHERE id=?", (chunk["memory_id"],)))
        self.assertTrue(self.store.verify_evidence()["ok"])

    def test_evidence_corruption_never_returns_verified_knowledge(self):
        source = asyncio.run(self.knowledge.add("Record", "immutable evidence observation"))
        (self.settings.evidence_dir / source["source_evidence"]["path"]).write_text("tampered")
        with self.assertRaisesRegex(PolicyError, "integrity"):
            asyncio.run(self.knowledge.search("observation"))

    def test_episode_and_unknown_project_or_kind_guards(self):
        project = Hila(self.store).create_project("episode-project")["id"]
        episode = asyncio.run(self.knowledge.record_episode("worker observed a local fixture", project_id=project, provenance="fixture execution"))
        hits = asyncio.run(self.knowledge.search("worker"))["hits"]
        self.assertEqual(hits[0]["episode_id"], episode["id"])
        with self.assertRaises(PolicyError):
            asyncio.run(self.knowledge.add("Invalid", "content", project_id="missing"))
        with self.assertRaises(PolicyError):
            asyncio.run(self.knowledge.add("Invalid", "content", kind="GUARANTEED_FACT"))

    def test_existing_memory_optional_real_vector_adapter_is_used(self):
        source = asyncio.run(self.knowledge.add("Vector record", "orbital telescope"))
        memory_id = source["chunks"][0]["memory_id"]
        self.store.execute("UPDATE memories SET embedding_json='[1.0,0.0]',embedding_model='test-real-vector-adapter' WHERE id=?", (memory_id,))
        class VectorAdapter:
            async def embed(self, text):
                return {"available": True, "model": "test-real-vector-adapter", "vector": [1, 0], "errors": []}
        self.memory.router = VectorAdapter()
        result = asyncio.run(self.knowledge.search("astronomy"))
        self.assertTrue(result["retrieval"]["semantic"])
        self.assertEqual(result["hits"][0]["document_id"], source["id"])
        self.assertTrue(result["hits"][0]["match"]["semantic"])


class NativeTests(V101Data):
    def setUp(self):
        super().setUp()
        self.commander = DesktopCommander(self.store, self.settings)
        self.permissions = Permissions(self.store)
        self.native = NativeTools(self.store, self.settings, self.commander, self.policy, self.permissions)
        (self.commander.root / "note.txt").write_text("owner workspace content")
        (self.commander.root / "tests").mkdir()

    def lease(self, capability, resource="workspace:.", grant_permission=True):
        if grant_permission:
            self.permissions.grant("master", capability, resource=resource)
        return self.policy.grant("master", [capability], {"resources": [resource]}, ttl=120)

    def test_missing_permission_blocks_even_valid_lease_and_no_file_evidence(self):
        lease = self.lease("filesystem.read", "workspace:note.txt", grant_permission=False)
        with self.assertRaisesRegex(PolicyError, "Permission"):
            asyncio.run(self.native.invoke("filesystem.read", {"path": "note.txt"}, lease["id"]))
        self.assertEqual(self.store.all("SELECT * FROM evidence"), [])

    def test_permission_cannot_replace_lease_or_expand_resource(self):
        with self.assertRaises(PolicyError):
            asyncio.run(self.native.invoke("filesystem.read", {"path": "note.txt"}, "missing"))
        lease = self.lease("filesystem.read", "workspace:.")
        with self.assertRaises(PolicyError):
            asyncio.run(self.native.invoke("filesystem.read", {"path": "note.txt"}, lease["id"]))

    def test_actual_file_read_produces_evidence_with_both_rights(self):
        lease = self.lease("filesystem.read", "workspace:note.txt")
        result = asyncio.run(self.native.invoke("filesystem.read", {"path": "note.txt"}, lease["id"]))
        self.assertEqual(result["result"]["content"], "owner workspace content")
        self.assertEqual(result["evidence"]["kind"], "native.result")
        self.assertTrue(self.store.verify_evidence()["ok"])

    def test_write_remains_preview_then_permission_rechecked_at_execution(self):
        lease = self.lease("filesystem.write", "workspace:note.txt")
        preview = self.native.preview("filesystem.write", {"path": "note.txt", "content": "approved changed content"}, lease["id"])
        self.assertEqual((self.commander.root / "note.txt").read_text(), "owner workspace content")
        with self.assertRaises(PolicyError):
            self.native.execute(preview["id"], lease["id"])
        self.store.execute("UPDATE approvals SET status='APPROVED' WHERE id=?", (preview["id"],))
        deny = self.permissions.grant("master", "filesystem.write", "workspace:note.txt", effect="DENY", reason="revoked")
        with self.assertRaisesRegex(PolicyError, "revoked"):
            self.native.execute(preview["id"], lease["id"])
        self.permissions.revoke(deny["id"])
        executed = self.native.execute(preview["id"], lease["id"])
        self.assertTrue(executed["ok"])
        self.assertEqual((self.commander.root / "note.txt").read_text(), "approved changed content")

    def test_shell_arbitrary_process_and_workspace_escape_are_rejected(self):
        lease = self.lease("process.run")
        for command in ("bash", "powershell", "python -c", "rm", "curl"):
            with self.subTest(command=command), self.assertRaises(PolicyError):
                self.native.preview("process.run", {"command": command}, lease["id"])
        with self.assertRaises(PolicyError):
            self.native.preview("tests.run", {"start_dir": "../../"}, lease["id"])

    def test_constrained_test_argv_requires_owner_approval(self):
        lease = self.lease("tests.run")
        preview = self.native.preview("tests.run", {"start_dir": "tests", "pattern": "test_*.py"}, lease["id"])
        self.assertEqual(preview["preview"]["argv"], ["python", "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py"])
        self.assertFalse(preview["executed"])
        self.assertFalse(preview["preview"]["os_sandbox"])

    def test_approved_native_test_runner_executes_and_emits_actual_receipt(self):
        (self.commander.root / "tests" / "test_owned.py").write_text("import unittest\nclass LocalCheck(unittest.TestCase):\n def test_real_arithmetic(self):\n  self.assertEqual(sum([2, 3]), 5)\n")
        lease = self.lease("tests.run")
        preview = self.native.preview("tests.run", {"start_dir": "tests"}, lease["id"])
        self.store.execute("UPDATE approvals SET status='APPROVED' WHERE id=?", (preview["id"],))
        receipt = self.native.execute(preview["id"], lease["id"])
        self.assertTrue(receipt["ok"])
        self.assertEqual(receipt["exit_code"], 0)
        self.assertIn("Ran 1 test", receipt["stderr"])
        self.assertIn("evidence", receipt)
        self.assertTrue(self.store.verify_evidence()["ok"])
        self.assertEqual(self.store.one("SELECT status FROM approvals WHERE id=?", (preview["id"],))["status"], "EXECUTED")

    def test_optional_desktop_commander_and_browser_are_honest(self):
        registry = {tool["name"]: tool for tool in self.native.registry()["tools"]}
        self.assertEqual(registry["desktop_commander"]["status"], "UNCONFIGURED")
        self.assertFalse(registry["desktop_commander"]["details"]["required_for_boot"])
        self.assertEqual(registry["browser"]["status"], "OPTIONAL")
        self.assertFalse(registry["browser"]["details"]["launch_verified"])

    def test_local_http_distinct_from_remote_and_no_redirect_follow(self):
        for url in ("http://example.com", "http://localhost:8080", "file:///etc/passwd", "http://127.0.0.1:80", "http://u:p@127.0.0.1:8080"):
            with self.subTest(url=url), self.assertRaises(PolicyError):
                self.native._local_url(url)
        url = "http://127.0.0.1:11434/api/tags"
        lease = self.lease("local.http", url)
        async def run_in_place(function, *args):
            return function(*args)
        with patch("danidin.native.http.client.HTTPConnection") as client:
            client.return_value.getresponse.return_value.status = 302
            with patch("danidin.native.asyncio.to_thread", run_in_place), self.assertRaisesRegex(PolicyError, "redirects"):
                asyncio.run(self.native.invoke("local.http", {"url": url}, lease["id"]))
            self.assertEqual(client.return_value.request.call_args[0][0], "GET")

    def test_browser_native_adapter_checks_both_rights_and_reports_actual_absence(self):
        self.store.execute("INSERT INTO sources(id,url,domain,allowed) VALUES ('browser-source','fixture://sample.html','fixture',1)")
        self.native.browser = Netz(self.store, self.settings, self.policy)
        lease = self.policy.grant("master", ["browser.navigate"], {"domains": ["fixture"]}, ttl=120)
        with self.assertRaisesRegex(PolicyError, "Permission"):
            asyncio.run(self.native.invoke("browser.navigate", {"source_id": "browser-source"}, lease["id"]))
        self.permissions.grant("master", "browser.navigate", "fixture")
        @asynccontextmanager
        async def unavailable():
            raise _Unavailable("Test-controlled missing Chromium")
            yield
        with patch.object(self.native.browser, "_session", unavailable):
            result = asyncio.run(self.native.invoke("browser.navigate", {"source_id": "browser-source"}, lease["id"]))
        self.assertFalse(result["result"]["available"])
        self.assertEqual(result["result"]["evidence"], [])
        session = self.native.browser.sessions()[0]
        self.assertEqual(session["state"], "UNAVAILABLE")
        self.assertEqual(session["isolated"], 1)
        self.assertEqual(json.loads(session["evidence_ids_json"]), [])
        self.assertTrue(Path(session["downloads_dir"]).is_dir())


class BrowserSessionTests(V101Data):
    def test_modified_approved_browser_preview_fails_before_chromium_or_network(self):
        browser = Netz(self.store, self.settings, self.policy)
        lease = self.policy.grant("netz", ["browser.interact"], {"domains": ["fixture"]}, ttl=120)
        preview = {"action": {"type": "fill", "selector": "#note", "value": "owner approved text"}, "lease_id": lease["id"]}
        preview["signature"] = browser._preview_signature(preview)
        preview["action"]["value"] = "changed after owner approval"
        approval = uid()
        self.store.execute("INSERT INTO approvals (id,action_type,preview_json,status,created_at,expires_at) VALUES (?,?,?,?,?,?)", (approval, "browser.fill", canonical_json(preview), "APPROVED", time.time(), time.time()+60))
        with self.assertRaisesRegex(PolicyError, "integrity"):
            asyncio.run(browser.execute(approval))
        self.assertEqual(self.store.one("SELECT status FROM approvals WHERE id=?", (approval,))["status"], "FAILED")
        self.assertIsNotNone(self.store.one("SELECT revoked_at FROM leases WHERE id=?", (lease["id"],))["revoked_at"])
        self.assertEqual(browser.sessions()[0]["state"], "FAILED")

    def test_real_async_cancellation_persists_terminal_session(self):
        self.store.execute("INSERT INTO sources(id,url,domain,allowed) VALUES ('cancel-source','fixture://sample.html','fixture',1)")
        browser = Netz(self.store, self.settings, self.policy)
        async def exercise():
            never = asyncio.Future()
            async def wait():
                return await never
            task = asyncio.create_task(browser._tracked("cancel-source", "cancel-test", wait))
            await asyncio.sleep(0)
            session = browser.sessions()[0]
            self.assertEqual(session["state"], "RUNNING")
            browser.cancel(session["id"])
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertEqual(browser.sessions()[0]["state"], "CANCELLED")
            with self.assertRaises(PolicyError):
                browser.cancel(session["id"])
        asyncio.run(exercise())
        self.assertTrue(self.store.verify_events()["ok"])

    def test_browser_human_gate_sensitive_types_are_permanently_unsupported(self):
        browser = Netz(self.store, self.settings, self.policy)
        for action in ("login", "password", "2fa", "captcha", "payment", "identity"):
            with self.subTest(action=action), self.assertRaisesRegex(PolicyError, "Human Gate"):
                asyncio.run(browser.dry_run("missing", {"type": action}))
        self.assertEqual(browser.sessions(), [])


class SecretsTests(V101Data):
    def test_env_precedence_protected_fallback_and_no_values_in_status(self):
        secrets = SecretStore(self.settings)
        result = secrets.set("TEST_API_KEY", "local-sensitive-value")
        self.assertNotIn("local-sensitive-value", str(result))
        self.assertNotIn("local-sensitive-value", str(secrets.status()))
        self.assertEqual(secrets.get("TEST_API_KEY"), "local-sensitive-value")
        with patch.dict(os.environ, {"DANI_SECRET_TEST_API_KEY": "environment-sensitive-value"}):
            self.assertEqual(secrets.get("TEST_API_KEY"), "environment-sensitive-value")
            self.assertNotIn("environment-sensitive-value", repr(secrets))
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(secrets.path.stat().st_mode), 0o600)
            self.assertFalse(secrets.status()["encrypted_at_rest"])
        secrets.delete("TEST_API_KEY")
        self.assertIsNone(secrets.get("TEST_API_KEY"))

    def test_recursive_header_token_query_pem_and_explicit_value_redaction(self):
        value = {"authorization": "Bearer private-header", "nested": [{"api_key": "private-value", "text": "token='secret token with spaces' url=https://name:pass@example.com?token=secret", "tokens": 42}], "text": "sk-abcdefghijklmnop -----BEGIN PRIVATE KEY-----\nmaterial\n-----END PRIVATE KEY----- outside-specific-value"}
        output = redact(value, secrets=["outside-specific-value"])
        serialized = json.dumps(output)
        for private in ("private-header", "private-value", "secret token", "name:pass", "abcdefghijklmnop", "material", "outside-specific-value"):
            self.assertNotIn(private, serialized)
        self.assertEqual(output["nested"][0]["tokens"], 42)
        self.assertIn(MASK, serialized)

    def test_local_values_redact_unstructured_errors(self):
        secrets = SecretStore(self.settings)
        secrets.set("SERVICE_KEY", "opaque-private-service-value")
        self.assertEqual(secrets.redact("server echoed opaque-private-service-value"), "server echoed [REDACTED]")

    def test_invalid_names_permissions_and_symlink_are_rejected(self):
        secrets = SecretStore(self.settings)
        for name in ("../escape", "", "a-b", "x/y"):
            with self.subTest(name=name), self.assertRaises(SecretError):
                secrets.set(name, "value")
        secrets.set("SAFE", "value")
        if os.name != "nt":
            secrets.path.chmod(0o644)
            with self.assertRaises(SecretError):
                secrets.get("SAFE")
            secrets.path.chmod(0o600)
        secrets.path.unlink()
        external = Path(self.temporary.name) / "outside.txt"
        external.write_text("{}")
        secrets.path.symlink_to(external)
        with self.assertRaises(SecretError):
            secrets.get("SAFE")

    def test_environment_store_does_not_mutate_environment(self):
        with patch.dict(os.environ, {"DANI_SECRET_TEST": "environment-value"}):
            env = EnvSecretStore()
            self.assertEqual(env.get("TEST"), "environment-value")
            with self.assertRaises(SecretError):
                env.set("TEST", "replacement")
            self.assertEqual(env.get("TEST"), "environment-value")


if __name__ == "__main__":
    unittest.main()
