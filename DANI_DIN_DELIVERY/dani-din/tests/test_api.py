"""Owner boundary and real offline API workflows, with isolated data."""
import inspect
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from danidin.api import COOKIE_NAME, SESSION_SECONDS, create_app
from danidin.config import Settings
from danidin.engine import Engine
from danidin.storage import Store, now, uid


class APITests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = Settings(data_dir=Path(self.temp.name), models=(), embedding_model="", worker_poll=0.01)
        self.settings.ensure()
        self.store = Store(self.settings)
        self.engine = Engine(self.store, self.settings)
        self.addAsyncCleanup(self.engine.stop)
        self.app = create_app(self.settings, self.engine)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app, client=("127.0.0.1", 43500)),
                                        base_url="http://127.0.0.1:7475")
        self.addAsyncCleanup(self.client.aclose)
        self.token = self.settings.token_path.read_text().strip()
        self.csrf = ""
        (self.settings.fixtures_dir / "research.txt").write_text(
            "Battery measurement: solar efficiency rose 12 percent. Technical evidence includes 100 trials. "
            "A local renewable-energy research grant opens in October 2026.", encoding="utf-8")

    async def login(self):
        result = await self.client.post("/api/session", json={"token": self.token})
        self.assertEqual(result.status_code, 200, result.text)
        self.csrf = result.json()["csrf"]
        self.client.headers["x-csrf-token"] = self.csrf
        return result

    async def post(self, path, body=None):
        return await self.client.post("/api/" + path, json=body)

    async def drain(self):
        for _ in range(30):
            result = self.engine.run_once()
            if inspect.isawaitable(result):
                result = await result
            if not result:
                return
        self.fail("Offline jobs did not drain")

    async def source(self):
        result = await self.post("sources", {"url": "fixture://research.txt", "license": "CC0", "terms_checked": True})
        self.assertEqual(result.status_code, 200, result.text)
        return result.json()

    async def test_owner_login_cookie_csrf_logout_and_no_embedded_token(self):
        self.assertEqual((await self.client.get("/api/status")).status_code, 401)
        page = await self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertNotIn(self.token, page.text)
        self.assertIn("script-src 'self'", page.headers["content-security-policy"])
        login = await self.login()
        cookie = login.headers["set-cookie"].lower()
        self.assertIn("httponly", cookie)
        self.assertIn("samesite=strict", cookie)
        self.assertNotIn(self.token, login.text)
        session = await self.client.get("/api/session")
        self.assertEqual(session.json()["csrf"], self.csrf)
        self.client.headers.pop("x-csrf-token")
        self.assertEqual((await self.post("worker/stop")).status_code, 403)
        self.client.headers["x-csrf-token"] = "incorrect"
        self.assertEqual((await self.post("sources", {"url": "fixture://research.txt"})).status_code, 403)
        self.client.headers["x-csrf-token"] = self.csrf
        self.assertEqual((await self.client.delete("/api/session")).status_code, 200)
        self.assertEqual((await self.client.get("/api/status")).status_code, 401)

    async def test_rebinding_origin_and_remote_peer_are_rejected(self):
        await self.login()
        self.assertEqual((await self.client.get("/api/status", headers={"Host": "attacker.example:7475"})).status_code, 400)
        self.assertEqual((await self.client.get("/api/status", headers={"Host": "127.0.0.1:9999"})).status_code, 400)
        self.assertEqual((await self.client.post("/api/worker/stop", headers={"Origin": "https://attacker.example"})).status_code, 403)
        self.assertEqual((await self.client.post("/api/worker/stop", headers={"Origin": "http://localhost:7475"})).status_code, 403)
        self.assertEqual((await self.client.get("/api/status", headers={"Sec-Fetch-Site": "cross-site"})).status_code, 403)
        self.assertEqual((await self.client.post("/api/worker/stop", headers={"Origin": "http://127.0.0.1:7475"})).status_code, 200)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app, client=("203.0.113.8", 1000)),
                                     base_url="http://127.0.0.1:7475") as remote:
            self.assertEqual((await remote.get("/")).status_code, 403)

    async def test_login_expiry_rate_limit_and_body_bounds(self):
        for _ in range(8):
            self.assertEqual((await self.post("session", {"token": "wrong"})).status_code, 401)
        self.assertEqual((await self.post("session", {"token": "wrong"})).status_code, 429)
        self.assertEqual((await self.client.post("/api/session", content=b"{}", headers={"Content-Length": "2100001"})).status_code, 413)
        with patch("danidin.api.time.time", return_value=9_999_999_999):
            await self.login()
        with patch("danidin.api.time.time", return_value=9_999_999_999 + SESSION_SECONDS + 1):
            self.assertEqual((await self.client.get("/api/status")).status_code, 401)

    async def test_offline_source_mission_findings_evidence_and_owner_export(self):
        await self.login()
        source = await self.source()
        duplicate = await self.source()
        self.assertEqual(source["id"], duplicate["id"])
        response = await self.post("missions", {"title": "Energy study", "outcome": "Find battery evidence", "source_ids": [source["id"]]})
        self.assertEqual(response.status_code, 200, response.text)
        mission = response.json()
        await self.drain()
        detail = (await self.client.get("/api/missions/" + mission["id"])).json()
        self.assertEqual(detail["mission"]["status"], "DONE")
        self.assertEqual(len(detail["jobs"]), 3)
        self.assertTrue(detail["findings"])
        finding = detail["findings"][0]
        artifact = await self.client.get("/api/evidence/" + finding["evidence_id"] + "/artifact")
        self.assertEqual(artifact.status_code, 200)
        self.assertIn("attachment", artifact.headers["content-disposition"])
        self.assertEqual(artifact.headers["content-type"], "application/octet-stream")
        verified = (await self.post("integrity/verify")).json()
        self.assertTrue(verified["events"]["ok"])
        self.assertTrue(verified["evidence"]["ok"])
        exported = await self.post("missions/" + mission["id"] + "/export")
        self.assertEqual(exported.status_code, 200, exported.text)
        approval = exported.json()
        pending = await self.post("approvals/" + approval["id"] + "/execute")
        self.assertEqual(pending.status_code, 403)
        self.assertEqual((await self.post("approvals/" + approval["id"] + "/decide", {"approved": True})).status_code, 200)
        executed = await self.post("approvals/" + approval["id"] + "/execute")
        self.assertEqual(executed.status_code, 200, executed.text)
        # The deduplicated finding remains visible in a subsequent mission's relation.
        again = (await self.post("missions", {"title": "Repeat study", "outcome": "Find battery evidence", "source_ids": [source["id"]]})).json()
        await self.drain()
        repeated = (await self.client.get("/api/missions/" + again["id"])).json()
        self.assertEqual(repeated["mission"]["status"], "DONE")
        self.assertEqual(len(repeated["findings"]), len(detail["findings"]))

    async def test_revocation_and_approval_decisions_require_owner_auth(self):
        await self.login()
        source = await self.source()
        self.client.headers.pop("x-csrf-token")
        rejected = await self.post("sources/" + source["id"] + "/revoke")
        self.assertEqual(rejected.status_code, 403)
        self.assertEqual(self.store.one("SELECT allowed FROM sources WHERE id=?", (source["id"],))["allowed"], 1)
        self.client.headers["x-csrf-token"] = self.csrf
        self.assertEqual((await self.post("sources/" + source["id"] + "/revoke")).status_code, 200)
        mission = await self.post("missions", {"title": "Blocked", "outcome": "Must not fetch", "source_ids": [source["id"]]})
        self.assertEqual(mission.status_code, 403)
        self.assertEqual((await self.post("sources/" + source["id"] + "/authorize", {"license": "CC0", "terms_checked": False})).status_code, 400)
        self.assertEqual((await self.post("sources/" + source["id"] + "/authorize", {"license": "CC0", "terms_checked": True})).status_code, 200)

    async def test_artifact_traversal_and_symlink_do_not_disclose_owner_token(self):
        await self.login()
        evidence = self.store.put_evidence(b"test evidence", "test", "test")
        malicious=uid()
        self.store.execute("INSERT INTO evidence VALUES(?,?,?,?,?,?,?)",(malicious,"test","test","../access.token",evidence["sha256"],"{}",now()))
        response = await self.client.get("/api/evidence/" + malicious + "/artifact")
        self.assertEqual(response.status_code, 403)
        self.assertNotIn(self.token, response.text)
        symlink = self.settings.evidence_dir / "linked.txt"
        symlink.symlink_to(self.settings.token_path)
        linked=uid()
        self.store.execute("INSERT INTO evidence VALUES(?,?,?,?,?,?,?)",(linked,"test","test","linked.txt",evidence["sha256"],"{}",now()))
        self.assertEqual((await self.client.get("/api/evidence/" + linked + "/artifact")).status_code, 403)

    async def test_memory_and_council_report_unavailable_generation_honestly(self):
        await self.login()
        added = await self.post("memory", {"content": "Local batteries can store solar energy.", "provenance": "owner note"})
        self.assertEqual(added.status_code, 200, added.text)
        self.assertFalse(added.json()["embedding_available"])
        retrieved = await self.client.get("/api/memory/search", params={"q": "batteries"})
        self.assertEqual(retrieved.status_code, 200, retrieved.text)
        self.assertIn("Local batteries", retrieved.text)
        answered = await self.post("memory/answer", {"question": "batteries"})
        self.assertEqual(answered.status_code, 200, answered.text)
        self.assertFalse(answered.json()["answer_available"])
        council = await self.post("council", {"question": "What is proven?"})
        self.assertEqual(council.status_code, 200, council.text)
        self.assertEqual(council.json()["generation_status"], "UNAVAILABLE")
        self.assertEqual(council.json()["independent_models"], 0)
        self.assertEqual((await self.client.delete("/api/memory/" + added.json()["id"])).status_code, 200)
        self.assertNotIn("Local batteries", (await self.client.get("/api/memory/search", params={"q": "batteries"})).text)

    async def test_exact_file_contents_and_command_arguments_survive_http_validation(self):
        await self.login()
        content="  שלום  \n"
        preview=(await self.post("workspace/write-preview",{"path":"spaces.txt","content":content})).json()
        self.assertEqual(preview["preview"]["content"],content)
        await self.post("approvals/"+preview["id"]+"/decide",{"approved":True})
        response=await self.post("approvals/"+preview["id"]+"/execute")
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual((self.settings.workspace_dir/"spaces.txt").read_text(),content)
        argv=["python","-c","import sys;print(repr(sys.argv[1]))","  padded  "]
        preview=(await self.post("workspace/command-preview",{"argv":argv})).json()
        self.assertEqual(preview["preview"]["argv"],argv)
        await self.post("approvals/"+preview["id"]+"/decide",{"approved":True})
        response=await self.post("approvals/"+preview["id"]+"/execute")
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()["stdout"].strip(),"'  padded  '")

    async def test_snapshot_restoration_pauses_and_resumes_worker(self):
        await self.login()
        snapshot = await self.post("snapshots")
        self.assertEqual(snapshot.status_code, 200, snapshot.text)
        name = snapshot.json()["name"]
        self.assertEqual((await self.post("worker/start")).status_code, 200)
        self.assertTrue(self.engine.running)
        restored = await self.post("snapshots/restore", {"name": name})
        self.assertEqual(restored.status_code, 200, restored.text)
        self.assertTrue(restored.json()["worker_resumed"])
        self.assertTrue(self.engine.running)
        await self.post("worker/stop")
        verified = await self.post("snapshots/verify", {"name": name})
        self.assertTrue(verified.json()["ok"])
        bad = await self.post("snapshots/restore", {"name": "../access.token"})
        self.assertEqual(bad.status_code, 403)
        self.assertFalse(self.engine.running)

    async def test_request_validation_does_not_echo_secrets(self):
        response = await self.post("session", {"token": self.token, "extra": "forbidden"})
        self.assertEqual(response.status_code, 422)
        self.assertNotIn(self.token, response.text)
        await self.login()
        self.assertEqual((await self.post("missions", {"title": "x", "outcome": "y", "source_ids": [], "priority": -1})).status_code, 422)


if __name__ == "__main__":
    unittest.main()
