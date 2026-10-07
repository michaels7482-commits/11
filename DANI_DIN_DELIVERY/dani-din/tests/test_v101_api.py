"""Versioned owner boundary and executable launcher/stream integration."""
import asyncio
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx

from danidin.api import create_app
from danidin.config import Settings
from danidin.engine import Engine
from danidin.exchange import Exchange, ExchangeRouter
from danidin.models import MAX_SYSTEM
from danidin.storage import Store, now, uid
from danidin.ui_bootstrap import issue
from danidin.v101_api import CHAT_SYSTEM_PREFIX, MEMORY_CONTEXT_LIMIT, ChatInput


class V101APITests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = Settings(Path(self.temp.name), models=(), embedding_model="")
        self.store = Store(self.settings)
        self.engine = Engine(self.store, self.settings)
        self.addAsyncCleanup(self.engine.stop)
        self.app = create_app(self.settings, self.engine)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app, client=("127.0.0.1", 33333)),
                                        base_url="http://127.0.0.1:7475")
        self.addAsyncCleanup(self.client.aclose)

    async def bootstrap(self):
        nonce = issue(self.settings)
        result = await self.client.post("/api/bootstrap", json={"nonce": nonce})
        self.assertEqual(result.status_code, 200, result.text)
        self.client.headers["x-csrf-token"] = result.json()["csrf"]
        return nonce, result

    async def test_launcher_is_one_use_hash_only_and_creates_protected_session(self):
        nonce = issue(self.settings)
        files = list(self.settings.data_dir.glob("ui-bootstrap-*.json"))
        self.assertEqual(len(files), 1)
        self.assertNotIn(nonce, files[0].read_text())
        response = await self.client.post("/api/bootstrap", json={"nonce": nonce})
        self.assertEqual(response.status_code, 200)
        self.assertIn("HttpOnly", response.headers["set-cookie"])
        self.assertIn("SameSite=strict", response.headers["set-cookie"])
        self.assertEqual((await self.client.post("/api/bootstrap", json={"nonce": nonce})).status_code, 401)
        self.assertEqual((await self.client.get("/api/session")).status_code, 200)
        self.assertEqual(list(self.settings.data_dir.glob("ui-bootstrap-*.json")), [])

    async def test_expired_launcher_and_foreign_origin_are_rejected(self):
        with patch("danidin.ui_bootstrap.time.time", return_value=1000):
            nonce = issue(self.settings)
        self.assertEqual((await self.client.post("/api/bootstrap", json={"nonce": nonce})).status_code, 401)
        nonce = issue(self.settings)
        forbidden = await self.client.post("/api/bootstrap", json={"nonce": nonce}, headers={"Origin": "https://foreign.example"})
        self.assertEqual(forbidden.status_code, 403)
        self.assertEqual((await self.client.post("/api/bootstrap", json={"nonce": nonce})).status_code, 200)

    async def test_versioned_mutations_need_login_csrf_and_project_version(self):
        body = {"title": "Studio plan", "current_goal": "Create a local brief"}
        self.assertEqual((await self.client.post("/api/v1/projects", json=body)).status_code, 401)
        await self.bootstrap()
        csrf = self.client.headers.pop("x-csrf-token")
        self.assertEqual((await self.client.post("/api/v1/projects", json=body)).status_code, 403)
        self.client.headers["x-csrf-token"] = csrf
        response = await self.client.post("/api/v1/projects", json=body)
        self.assertEqual(response.status_code, 200, response.text)
        project = response.json()
        changed = await self.client.patch("/api/v1/projects/" + project["id"], json={"current_goal": "Updated", "expected_version": 1})
        self.assertEqual(changed.status_code, 200, changed.text)
        stale = await self.client.patch("/api/v1/projects/" + project["id"], json={"current_goal": "Stale overwrite", "expected_version": 1})
        self.assertEqual(stale.status_code, 403)
        status = (await self.client.get("/api/v1/status")).json()
        self.assertEqual(status["api_version"], "v1")
        self.assertIn("observability", status)

    async def test_resume_contract_endpoint_reports_checkpoint_state(self):
        await self.bootstrap()
        source_id = uid()
        mission_id = uid()
        job_id = uid()
        self.store.execute("INSERT INTO sources(id,url,domain,license,allowed,refresh_interval,last_fetch_at) VALUES(?,?,?,?,?,?,?)",
                           (source_id, "https://example.com/resume", "example.com", "test", 1, 3600, None))
        self.store.execute("INSERT INTO missions(id,title,outcome,status,priority,next_action,next_check_at,source_ids_json,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                           (mission_id, "Resume mission", "Continue safely", "READY", 90, "Continue from saved state", now(), json.dumps([source_id]), now(), now()))
        self.store.execute("INSERT INTO jobs(id,mission_id,source_id,scout,status,attempts,max_attempts,available_at,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                           (job_id, mission_id, source_id, "resume", "PENDING", 0, 2, 0, now()))
        self.engine.detectives.checkpoint(job_id, "cursor", {"step": 7})
        response = await self.client.get("/api/v1/jobs/" + job_id + "/resume-contract")
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["where_i_was"]["data"], {"step": 7})
        self.assertEqual(body["what_is_saved"]["cursor"], {"step": 7})
        self.assertIn("without restarting", body["next_action"])

    async def test_observability_is_aggregate_and_payload_free(self):
        await self.bootstrap()
        response = await self.client.get("/api/v1/observability")
        self.assertEqual(response.status_code, 200, response.text)
        metrics = response.json()
        self.assertIn("queue_depth", metrics)
        self.assertIn("unresolved_dead_letters", metrics)
        self.assertIn("workers", metrics)
        self.assertIn("schedule_dispatches", metrics)
        self.assertIn("completed_job_latency_24h", metrics)
        serialized = json.dumps(metrics, sort_keys=True)
        self.assertNotIn("payload_json", serialized)
        self.assertNotIn("preview_json", serialized)
        self.assertNotIn("content", serialized)

    async def test_provider_api_never_accepts_raw_keys_and_zero_spend_is_default(self):
        await self.bootstrap()
        providers = await self.client.get("/api/v1/providers")
        self.assertEqual(providers.status_code, 200)
        self.assertTrue(providers.json()["items"])
        private = "do-not-echo-this-credential"
        rejected = await self.client.patch("/api/v1/providers/openai", json={"api_key": private})
        self.assertEqual(rejected.status_code, 422)
        self.assertNotIn(private, rejected.text)
        usage = (await self.client.get("/api/v1/usage")).json()
        self.assertTrue(usage["zero_spend"])
        self.assertEqual(usage["hard_ceiling_microusd"], 0)
        unavailable = await self.client.post("/api/v1/chat/stream", json={"question": "Hello", "policy": "LOCAL_ONLY"})
        self.assertEqual(unavailable.status_code, 200)
        self.assertIn("event: failed", unavailable.text)
        self.assertNotIn("event: completed", unavailable.text)

    async def test_real_provider_stream_produces_delta_usage_evidence_and_receipt(self):
        def transport(request):
            if request.url.path.endswith("/generate"):
                return httpx.Response(200, headers={"content-type": "application/x-ndjson"}, content=(
                    '{"model":"fixture-local","response":"שלום ","done":false}\n'
                    '{"model":"fixture-local","response":"עולם","done":true,"prompt_eval_count":5,"eval_count":2}\n'
                ).encode())
            return httpx.Response(404)

        exchange = Exchange(self.store, self.settings, transport=httpx.MockTransport(transport))
        exchange.configure("ollama", enabled=True, models=[{"id": "fixture-local"}])
        self.engine.exchange = exchange
        self.engine.exchange_router = ExchangeRouter(self.store, self.settings, exchange)
        self.engine.ledger = self.engine.exchange_router.ledger
        await self.bootstrap()
        response = await self.client.post("/api/v1/chat/stream", json={"question": "ברך אותי", "policy": "MANUAL", "provider": "ollama", "model": "fixture-local"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("event: delta", response.text)
        self.assertIn("event: completed", response.text)
        events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
        completed = next(event["result"] for event in events if event.get("type") == "completed")
        self.assertEqual(completed["text"], "שלום עולם")
        self.assertFalse(completed["claims_verified"])
        self.assertEqual(completed["receipt"]["status"], "COMPLETED")
        self.assertTrue(self.store.verify_evidence()["ok"])
        self.assertTrue(self.store.verify_events()["ok"])
        usage = self.engine.ledger.summary()
        self.assertEqual(usage["today"]["input_tokens"], 5)
        self.assertEqual(usage["today"]["output_tokens"], 2)
        self.assertEqual(usage["today"]["charged_microusd"], 0)

    async def test_large_escaped_memory_context_fits_provider_system_limit(self):
        for index in range(8):
            await self.engine.memory.add("atlas " + "אב\t\x01" * 1800, provenance="owner-note-" + str(index))
        submitted = []

        def transport(request):
            payload = json.loads(request.content)
            submitted.append(payload)
            return httpx.Response(200, headers={"content-type": "application/x-ndjson"}, content=(
                '{"model":"fixture-local","response":"Bounded context received",'
                '"done":true,"prompt_eval_count":5,"eval_count":2}\n'
            ).encode())

        exchange = Exchange(self.store, self.settings, transport=httpx.MockTransport(transport))
        exchange.configure("ollama", enabled=True, models=[{"id": "fixture-local"}])
        self.engine.exchange = exchange
        self.engine.exchange_router = ExchangeRouter(self.store, self.settings, exchange)
        await self.bootstrap()
        response = await self.client.post("/api/v1/chat/stream", json={
            "question": "atlas", "policy": "MANUAL", "provider": "ollama", "model": "fixture-local"})
        self.assertIn("event: completed", response.text, response.text)
        self.assertEqual(len(submitted), 1)
        system = submitted[0]["system"]
        self.assertLessEqual(len(system), MAX_SYSTEM)
        self.assertTrue(system.startswith(CHAT_SYSTEM_PREFIX))
        quoted = system[len(CHAT_SYSTEM_PREFIX):]
        self.assertLessEqual(len(quoted), MEMORY_CONTEXT_LIMIT)
        hits = json.loads(quoted)
        self.assertTrue(hits, "Clipping should retain evidence rather than discard all matching memory")
        self.assertTrue(all(hit["provenance"].startswith("owner-note-") for hit in hits))
        self.assertTrue(any("\x01" in hit["content"] for hit in hits))
        events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
        context = next(event for event in events if "hits" in event)
        self.assertTrue(context["context_truncated"])
        self.assertEqual(context["hits"], hits)

    async def test_stream_disconnect_closes_provider_and_releases_reservation_before_cancel(self):
        def transport(request):
            return httpx.Response(200, headers={"content-type": "application/x-ndjson"}, content=(
                '{"model":"fixture-local","response":"First ","done":false}\n'
                '{"model":"fixture-local","response":"second ","done":false}\n'
                '{"model":"fixture-local","response":"last","done":true,"prompt_eval_count":5,"eval_count":2}\n'
            ).encode())

        exchange = Exchange(self.store, self.settings, transport=httpx.MockTransport(transport))
        exchange.configure("ollama", enabled=True, models=[{"id": "fixture-local"}])
        self.engine.exchange = exchange
        self.engine.exchange_router = ExchangeRouter(self.store, self.settings, exchange)

        class DisconnectAfterOneDelta:
            checks = 0

            async def is_disconnected(self):
                self.checks += 1
                return self.checks > 1

        routes = []
        for route in self.app.routes:
            routes.extend(route.original_router.routes if hasattr(route, "original_router") else [route])
        endpoint = next(route.endpoint for route in routes if getattr(route, "path", None) == "/api/v1/chat/stream")
        response = await endpoint(ChatInput(question="Stream and stop", policy="MANUAL",
                                           provider="ollama", model="fixture-local"), DisconnectAfterOneDelta())
        iterator = response.body_iterator
        self.assertIn("event: started", await anext(iterator))
        self.assertIn("event: context", await anext(iterator))
        self.assertIn("event: delta", await anext(iterator))
        self.assertTrue(exchange.active, "The real adapter must be active before disconnect")
        with self.assertRaises(StopAsyncIteration):
            await anext(iterator)
        self.assertEqual(exchange.active, {})
        self.assertEqual(exchange.permits, {})
        self.assertEqual(asyncio.current_task().cancelling(), 0, "Cleanup must not cancel its own response task")
        reservations = self.store.all("SELECT status FROM reservations")
        self.assertEqual([row["status"] for row in reservations], ["RELEASED"])
        self.assertEqual(self.store.one("SELECT count(*) n FROM usage_ledger")["n"], 0)
        self.assertEqual(self.store.one("SELECT count(*) n FROM receipts WHERE kind='CHAT_GENERATION'")["n"], 0)


if __name__ == "__main__":
    unittest.main()
