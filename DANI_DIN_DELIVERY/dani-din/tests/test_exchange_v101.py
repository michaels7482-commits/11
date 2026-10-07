"""V101 inference wire, spend policy, streams and council tests with explicit HTTP mocks."""
from __future__ import annotations

import asyncio
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from danidin.config import Settings
from danidin.council_exchange import ROLES, VERDICTS, V101Council
from danidin.exchange import CATALOG, POLICIES, Exchange, ExchangeError, ExchangeRouter
from danidin.storage import Store


async def public_dns(host):
    return ["93.184.216.34"]


class ExchangeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.settings = Settings(Path(self.temp.name), models=("test-alpha", "test-beta", "test-gamma"), model_timeout=0.3)
        self.store = Store(self.settings)
        self.requests = []
        self.handler = lambda request: httpx.Response(503)
        def handler(request):
            self.requests.append(request)
            return self.handler(request)
        self.exchange = Exchange(self.store, self.settings, transport=httpx.MockTransport(handler), resolver=public_dns)
        self.router = ExchangeRouter(self.store, self.settings, self.exchange)
        self.environment = patch.dict(os.environ, {"OPENAI_API_KEY": "test-secret-never-log", "ANTHROPIC_API_KEY": "test-anthropic-secret", "GEMINI_API_KEY": "test-gemini-secret"})
        self.environment.start()

    async def asyncTearDown(self):
        self.environment.stop()
        self.temp.cleanup()

    def configure_cloud(self, identity="openai", **metadata):
        self.exchange.configure(identity, enabled=True, models=[{"id": "models/test-discovered" if identity == "gemini" else "test-discovered", "metadata": metadata,
            "pricing": {"input_microusd_per_million": 1000000, "output_microusd_per_million": 2000000, "cached_microusd_per_million": 500000}}])

    def paid_budget(self, ceiling=100000):
        return self.router.ledger.configure_budget("monthly", ceiling, zero_spend=False)

    async def test_catalog_has_all_required_families_without_cloud_model_inventions(self):
        providers = self.exchange.list_providers()
        self.assertEqual(set(row["id"] for row in providers), set(CATALOG))
        self.assertEqual(len(providers), 16)
        for provider in providers:
            if provider["kind"] == "CLOUD":
                self.assertEqual(provider["status"], "UNCONFIGURED")
                self.assertEqual(provider["models"], [])
        result = await self.exchange.healthcheck("anthropic")
        self.assertEqual(result["status"], "UNCONFIGURED")
        self.assertEqual(self.requests, [])

    async def test_zero_spend_and_unknown_cost_block_http_before_paid_inference(self):
        self.configure_cloud()
        for policy in ("ZERO_SPEND_AUTO", "FREE_ONLY", "QUALITY_FIRST"):
            result = await self.router.generate("question", policy=policy, provider="openai")
            self.assertFalse(result["available"])
            self.assertTrue(any(error["kind"] == "ZERO_SPEND" for error in result["errors"]))
        self.assertEqual(self.requests, [])
        self.paid_budget()
        self.exchange.configure("openai", models=[{"id": "test-without-pricing"}])
        result = await self.router.generate("question", policy="MANUAL", provider="openai", model="test-without-pricing")
        self.assertFalse(result["available"])
        self.assertEqual(result["errors"][0]["kind"], "COST_UNKNOWN")
        self.assertEqual(self.requests, [])

    async def test_cloud_raw_adapter_cannot_bypass_reservation_gate(self):
        self.configure_cloud()
        direct = await self.exchange.generate("openai", "test-discovered", "question")
        self.assertFalse(direct["available"])
        self.assertEqual(direct["errors"][0]["kind"], "POLICY_GATE")
        self.assertEqual(self.requests, [])

    async def test_monthly_and_mission_hard_ceilings_block_before_http(self):
        self.configure_cloud()
        self.paid_budget(1)
        result = await self.router.generate("question", policy="MANUAL", provider="openai", model="test-discovered")
        self.assertFalse(result["available"])
        self.assertEqual(self.requests, [])
        self.paid_budget()
        self.router.ledger.configure_budget("mission:test-mission", 1, zero_spend=False)
        result = await self.router.generate("question", policy="MANUAL", provider="openai", model="test-discovered", mission_id="test-mission")
        self.assertFalse(result["available"])
        self.assertEqual(self.requests, [])

    async def test_local_failover_reports_actual_model_identity_and_zero_money(self):
        def handler(request):
            body = json.loads(request.content)
            if body["model"] == "test-alpha":
                return httpx.Response(503)
            return httpx.Response(200, json={"model": "test-beta:actual", "response": "Mock local inference", "done": True, "prompt_eval_count": 7, "eval_count": 3})
        self.handler = handler
        result = await self.router.generate("question", policy="LOCAL_ONLY", provider="ollama")
        self.assertTrue(result["available"])
        self.assertEqual(result["model"], "test-beta:actual")
        self.assertEqual(result["ledger"]["charged_microusd"], 0)
        self.assertEqual(result["ledger"]["accounting_kind"], "LOCAL")
        self.assertEqual(result["usage"]["input_tokens"], 7)
        self.assertTrue(result["errors"])
        self.assertEqual(len(self.requests), 2)

    async def test_all_twelve_router_policies_execute_valid_selection_logic(self):
        self.exchange.configure("ollama", models=[{"id": "test-alpha", "metadata": {"vision": True, "context_tokens": 32768,
                                                                                   "coding_score": 8, "research_score": 7, "quality_score": 9, "latency_ms": 10}}])
        self.handler = lambda request: httpx.Response(200, json={"model": "test-alpha", "response": "Test actual wire response", "done": True})
        for policy in sorted(POLICIES):
            with self.subTest(policy=policy):
                kwargs = {"provider": "ollama", "model": "test-alpha"} if policy == "MANUAL" else {}
                result = await self.router.generate("question", policy=policy, **kwargs)
                self.assertTrue(result["available"])
                self.assertEqual(result["policy"], policy)
        self.assertEqual(len(self.requests), 12)
        with self.assertRaises(ExchangeError):
            await self.router.generate("question", policy="MANUAL")

    async def test_openai_actual_http_pinned_dns_credentials_not_audited_usage_and_cost(self):
        self.configure_cloud()
        self.paid_budget()
        self.handler = lambda request: httpx.Response(200, json={"model": "test-discovered:actual", "choices": [{"message": {"content": "Mock provider text"}}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 4, "prompt_tokens_details": {"cached_tokens": 2}, "cost": "0.000014"}})
        result = await self.router.generate("question", system="trusted system", policy="MANUAL", provider="openai", model="test-discovered")
        self.assertTrue(result["available"])
        request = self.requests[0]
        self.assertEqual(request.url.host, "93.184.216.34")
        self.assertEqual(request.headers["host"], "api.openai.com")
        self.assertEqual(request.extensions["sni_hostname"], "api.openai.com")
        self.assertEqual(request.headers["authorization"], "Bearer test-secret-never-log")
        self.assertEqual(json.loads(request.content)["max_completion_tokens"], 1024)
        self.assertEqual(result["ledger"]["reported_microusd"], 14)
        self.assertEqual(result["ledger"]["charged_microusd"], 14)
        self.assertNotIn("test-secret", json.dumps(self.store.all("SELECT payload_json FROM events")))
        self.assertTrue(self.store.verify_events()["ok"])

    async def test_token_derived_cost_is_not_mislabeled_as_provider_reported_bill(self):
        self.configure_cloud()
        self.paid_budget()
        self.handler = lambda request: httpx.Response(200, json={"choices": [{"message": {"content": "Mock text"}}], "usage": {"prompt_tokens": 10, "completion_tokens": 4}})
        result = await self.router.generate("question", policy="MANUAL", provider="openai", model="test-discovered")
        self.assertTrue(result["available"])
        self.assertEqual(result["usage_cost_estimate_microusd"], 18)
        self.assertIsNone(result["ledger"]["reported_microusd"])
        self.assertEqual(result["ledger"]["cost_status"], "ESTIMATED_UNKNOWN")
        self.assertEqual(result["ledger"]["charged_microusd"], result["estimated_cost"]["estimated_microusd"])

    async def test_anthropic_and_gemini_real_wire_shapes(self):
        self.paid_budget()
        self.configure_cloud("anthropic")
        self.handler = lambda request: httpx.Response(200, json={"model": "test-discovered", "content": [{"type": "text", "text": "Anthropic test text"}], "usage": {"input_tokens": 5, "output_tokens": 2}})
        result = await self.router.generate("question", system="system", policy="MANUAL", provider="anthropic", model="test-discovered")
        self.assertTrue(result["available"])
        self.assertEqual(self.requests[-1].url.path, "/v1/messages")
        self.assertEqual(self.requests[-1].headers["x-api-key"], "test-anthropic-secret")
        self.configure_cloud("gemini")
        self.handler = lambda request: httpx.Response(200, json={"modelVersion": "test-discovered-v1", "candidates": [{"content": {"parts": [{"text": "Gemini test text"}]}}],
                                                                    "usageMetadata": {"promptTokenCount": 8, "candidatesTokenCount": 2}})
        result = await self.router.generate("question", system="system", policy="MANUAL", provider="gemini", model="models/test-discovered")
        self.assertTrue(result["available"])
        request = self.requests[-1]
        self.assertEqual(request.url.path, "/v1beta/models/test-discovered:generateContent")
        self.assertEqual(request.headers["x-goog-api-key"], "test-gemini-secret")
        self.assertNotIn("key", str(request.url))
        self.assertEqual(json.loads(request.content)["systemInstruction"]["parts"][0]["text"], "system")

    async def test_discovery_is_actual_and_rename_data_is_preserved(self):
        self.handler = lambda request: httpx.Response(200, json={"models": [{"name": "actual-discovered-name", "digest": "test-digest"}]})
        result = await self.exchange.discover_models("ollama")
        self.assertTrue(result["available"])
        self.assertEqual(result["models"][0]["id"], "actual-discovered-name")
        self.exchange.configure("ollama", models=[])
        self.assertEqual(self.exchange.adapter("ollama").model_metadata("test-alpha"), {})
        self.assertEqual(next(row for row in self.exchange.list_providers() if row["id"] == "ollama")["models"], [])
        self.configure_cloud("gemini")
        self.handler = lambda request: httpx.Response(200, json={"models": [{"name": "models/renamed-test-model", "inputTokenLimit": 4000}]})
        result = await self.exchange.discover_models("gemini")
        self.assertEqual(result["models"][0]["metadata"]["context_tokens"], 4000)

    async def test_cloud_private_dns_redirect_and_endpoint_policy_fail_closed(self):
        self.configure_cloud()
        self.paid_budget()
        async def private_dns(host):
            return ["127.0.0.1"]
        self.exchange.resolver = private_dns
        result = await self.router.generate("question", policy="MANUAL", provider="openai", model="test-discovered")
        self.assertFalse(result["available"])
        self.assertEqual(result["errors"][0]["kind"], "NETWORK_POLICY")
        self.assertEqual(self.requests, [])
        self.exchange.resolver = public_dns
        self.handler = lambda request: httpx.Response(302, headers={"location": "https://private.invalid/"})
        result = await self.router.generate("question", policy="MANUAL", provider="openai", model="test-discovered")
        self.assertFalse(result["available"])
        self.assertEqual(result["errors"][0]["kind"], "REDIRECT_BLOCKED")
        self.assertEqual(len(self.requests), 1)
        for endpoint in ("http://api.openai.com/v1", "https://user:secret@api.openai.com/v1", "https://api.openai.com.attacker.invalid/v1", "https://api.openai.com:444/v1"):
            with self.subTest(endpoint=endpoint), self.assertRaises(ExchangeError):
                self.exchange.configure("openai", endpoint=endpoint)

    async def test_legitimate_free_quota_is_bounded_and_never_implies_paid_fallback(self):
        self.configure_cloud()
        self.exchange.configure("openai", legitimate_free_quota=True, free_remaining_tokens=3000, free_expires_at=time.time() + 100)
        self.handler = lambda request: httpx.Response(200, json={"choices": [{"message": {"content": "Free-quota test response"}}]})
        result = await self.router.generate("question", policy="ZERO_SPEND_AUTO", provider="openai", max_output_tokens=50)
        self.assertTrue(result["available"])
        self.assertEqual(result["ledger"]["accounting_kind"], "CONFIGURED_FREE_QUOTA")
        remaining = self.exchange.adapter("openai").config["free_remaining_tokens"]
        self.assertLess(remaining, 3000)
        self.exchange.configure("openai", free_remaining_tokens=1)
        before = len(self.requests)
        exhausted = await self.router.generate("question", policy="ZERO_SPEND_AUTO", provider="openai")
        self.assertFalse(exhausted["available"])
        self.assertEqual(len(self.requests), before)

    async def test_real_ollama_and_openai_stream_events_and_usage(self):
        local_wire = b'{"model":"test-alpha","response":"hello ","done":false}\n{"response":"world","done":true,"prompt_eval_count":4,"eval_count":2}\n'
        self.handler = lambda request: httpx.Response(200, headers={"content-type": "application/x-ndjson"}, content=local_wire)
        events = [event async for event in self.router.stream("question", policy="LOCAL_ONLY", provider="ollama", model="test-alpha")]
        self.assertEqual([event["type"] for event in events], ["delta", "delta", "completed"])
        self.assertEqual(events[-1]["result"]["text"], "hello world")
        self.assertEqual(events[-1]["result"]["ledger"]["charged_microusd"], 0)
        self.configure_cloud()
        self.paid_budget()
        wire = 'data: {"model":"test-discovered","choices":[{"delta":{"content":"hi"},"finish_reason":null}]}\n\ndata: {"choices":[{"delta":{},"finish_reason":"stop"}],"usage":{"prompt_tokens":3,"completion_tokens":1}}\n\ndata: [DONE]\n\n'
        self.handler = lambda request: httpx.Response(200, headers={"content-type": "text/event-stream"}, content=wire)
        events = [event async for event in self.router.stream("question", policy="MANUAL", provider="openai", model="test-discovered")]
        self.assertEqual(events[-1]["type"], "completed")
        self.assertEqual(events[-1]["result"]["text"], "hi")
        self.assertTrue(json.loads(self.requests[-1].content)["stream"])

    async def test_incomplete_stream_is_failed_not_fake_success(self):
        self.handler = lambda request: httpx.Response(200, headers={"content-type": "application/x-ndjson"}, content='{"response":"partial","done":false}\n')
        events = [event async for event in self.router.stream("question", policy="LOCAL_ONLY", provider="ollama", model="test-alpha")]
        self.assertEqual(events[0]["type"], "delta")
        self.assertEqual(events[-1]["type"], "failed")
        self.assertFalse(events[-1]["result"]["available"])
        self.assertTrue(any(error["kind"] == "INCOMPLETE" for error in events[-1]["result"]["errors"]))
        self.assertEqual(self.exchange.active, {})

    async def test_cancel_stops_actual_request_and_keeps_uncertain_paid_exposure(self):
        self.configure_cloud()
        self.paid_budget()
        started = asyncio.Event()
        async def slow(request):
            started.set()
            await asyncio.Event().wait()
        self.exchange.transport = httpx.MockTransport(slow)
        task = asyncio.create_task(self.router.generate("question", policy="MANUAL", provider="openai", model="test-discovered", request_id="test-cancel"))
        await started.wait()
        cancellation = await self.router.cancel("test-cancel")
        self.assertTrue(cancellation["cancel_requested"])
        with self.assertRaises(asyncio.CancelledError):
            await task
        row = self.store.one("SELECT * FROM reservations ORDER BY created_at DESC LIMIT 1")
        self.assertEqual(row["status"], "UNCERTAIN")
        self.assertGreater(row["charged_microusd"], 0)
        self.assertEqual(self.exchange.active, {})
        self.assertFalse((await self.router.cancel("test-cancel"))["cancel_requested"])

    async def test_anthropic_gemini_and_multiline_sse_are_real_streams(self):
        self.paid_budget()
        self.configure_cloud("anthropic")
        wire = '\n\n'.join('data: ' + json.dumps(value) for value in [
            {"type": "message_start", "message": {"model": "test-discovered", "usage": {"input_tokens": 4, "output_tokens": 0}}},
            {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "anthropic delta"}},
            {"type": "message_delta", "usage": {"output_tokens": 3}},
            {"type": "message_stop"}]) + '\n\n'
        self.handler = lambda request: httpx.Response(200, headers={"content-type": "text/event-stream"}, content=wire)
        events = [event async for event in self.router.stream("question", policy="MANUAL", provider="anthropic", model="test-discovered")]
        self.assertEqual(events[-1]["type"], "completed")
        self.assertEqual(events[-1]["result"]["text"], "anthropic delta")
        self.assertEqual(events[-1]["result"]["usage"]["input_tokens"], 4)
        self.assertEqual(events[-1]["result"]["usage"]["output_tokens"], 3)
        self.configure_cloud("gemini")
        # Canonical SSE permits one event to span multiple data: lines.
        wire = 'data: {"candidates": [\ndata: {"content":{"parts":[{"text":"gemini delta"}]},"finishReason":"STOP"}],\ndata: "usageMetadata":{"promptTokenCount":3,"candidatesTokenCount":2}}\n\n'
        self.handler = lambda request: httpx.Response(200, headers={"content-type": "text/event-stream"}, content=wire)
        events = [event async for event in self.router.stream("question", policy="MANUAL", provider="gemini", model="models/test-discovered")]
        self.assertEqual(events[-1]["type"], "completed")
        self.assertEqual(events[-1]["result"]["text"], "gemini delta")
        self.assertEqual(self.requests[-1].url.params["alt"], "sse")

    async def test_free_quota_contradiction_records_real_charge_and_disables_provider(self):
        self.configure_cloud()
        self.exchange.configure("openai", legitimate_free_quota=True, free_remaining_tokens=5000, free_expires_at=time.time() + 100)
        self.handler = lambda request: httpx.Response(200, json={"choices": [{"message": {"content": "Actual test response"}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 2, "cost": "0.000020"}})
        result = await self.router.generate("question", provider="openai")
        self.assertTrue(result["spend_policy_violation"])
        self.assertEqual(result["ledger"]["accounting_kind"], "PAID")
        self.assertEqual(result["ledger"]["charged_microusd"], 20)
        self.assertEqual(self.exchange.adapter("openai").configuration_status(), "UNCONFIGURED")
        before = len(self.requests)
        blocked = await self.router.generate("question", provider="openai")
        self.assertFalse(blocked["available"])
        self.assertEqual(len(self.requests), before)
        self.assertTrue(self.router.ledger.summary()["budgets"][0]["over_ceiling"])

    async def test_body_limit_and_overall_timeout_never_return_success(self):
        self.exchange.max_bytes = 128
        self.handler = lambda request: httpx.Response(200, json={"response": "x" * 200, "done": True})
        result = await self.router.generate("question", provider="ollama", model="test-alpha")
        self.assertFalse(result["available"])
        self.assertEqual(result["errors"][0]["kind"], "RESPONSE_TOO_LARGE")
        self.exchange.timeout = 0.01
        async def slow(request):
            await asyncio.sleep(0.1)
            return httpx.Response(200, json={"response": "late", "done": True})
        self.exchange.transport = httpx.MockTransport(slow)
        result = await self.router.generate("question", provider="ollama", model="test-alpha")
        self.assertFalse(result["available"])
        self.assertEqual(result["errors"][0]["kind"], "TIMEOUT")

    async def test_rate_limit_cooldown_is_persisted_without_same_provider_retry(self):
        self.configure_cloud()
        self.exchange.configure("openai", models=[{"id": name, "pricing": {"input_microusd_per_million": 1000000, "output_microusd_per_million": 1000000}}
                                                   for name in ("test-first", "test-second")])
        self.paid_budget()
        self.handler = lambda request: httpx.Response(429, headers={"retry-after": "90"})
        result = await self.router.generate("question", policy="QUALITY_FIRST", provider="openai")
        self.assertFalse(result["available"])
        self.assertEqual(len(self.requests), 1)
        self.assertEqual(result["errors"][0]["retry_after_seconds"], 90)
        before = len(self.requests)
        await self.router.generate("question", policy="QUALITY_FIRST", provider="openai")
        self.assertEqual(len(self.requests), before)
        rebuilt = Exchange(self.store, self.settings, transport=self.exchange.transport, resolver=public_dns)
        with self.assertRaises(ExchangeError) as error:
            rebuilt.adapter("openai")._headers()
        self.assertEqual(error.exception.code, "RATE_LIMIT")
        await rebuilt.healthcheck("openai")
        self.assertEqual(len(self.requests), 1)
        health = self.store.one("SELECT details_json FROM model_health WHERE provider_id='openai'")
        self.assertGreater(json.loads(health["details_json"])["cooldown_until"], time.time())

    async def test_lmstudio_llama_cpp_and_local_embeddings_use_local_protocol(self):
        self.exchange.configure("lmstudio", endpoint="http://localhost:1234/v1", models=[{"id": "test-local-openai"}])
        self.handler = lambda request: httpx.Response(200, json={"model": "test-local-openai", "choices": [{"message": {"content": "Local compatibility test"}}]})
        result = await self.router.generate("question", policy="MANUAL", provider="lmstudio", model="test-local-openai")
        self.assertTrue(result["available"])
        self.assertEqual(result["ledger"]["charged_microusd"], 0)
        self.assertEqual(str(self.requests[-1].url), "http://127.0.0.1:1234/v1/chat/completions")
        self.assertNotIn("authorization", self.requests[-1].headers)
        self.assertEqual(json.loads(self.requests[-1].content)["max_tokens"], 1024)
        self.exchange.configure("llama_cpp", models=[{"id": "test-local-openai"}])
        result = await self.router.generate("question", policy="MANUAL", provider="llama_cpp", model="test-local-openai")
        self.assertTrue(result["available"])
        self.assertEqual(self.requests[-1].url.port, 8081)
        self.handler = lambda request: httpx.Response(200, json={"model": "test-embedding", "data": [{"embedding": [3, 4]}]})
        embedded = await self.exchange.adapter("lmstudio").embed("text", "test-embedding")
        self.assertTrue(embedded["available"])
        self.assertEqual(embedded["vector"], [0.6, 0.8])
        self.assertEqual(self.requests[-1].url.path, "/v1/embeddings")
        with self.assertRaises(ExchangeError):
            self.exchange.configure("lmstudio", endpoint="http://192.168.1.2:1234")

    async def test_reported_decimal_money_rounds_up_without_binary_float_loss(self):
        self.configure_cloud()
        self.paid_budget()
        body = '{"choices":[{"message":{"content":"Test response"}}],"usage":{"prompt_tokens":1,"completion_tokens":1,"cost":0.0000010000000000000000001}}'
        self.handler = lambda request: httpx.Response(200, headers={"content-type": "application/json"}, content=body)
        result = await self.router.generate("question", policy="MANUAL", provider="openai", model="test-discovered")
        self.assertEqual(result["ledger"]["reported_microusd"], 2)
        self.assertEqual(result["ledger"]["charged_microusd"], 2)

    async def test_cached_usage_has_a_calculated_savings_estimate(self):
        self.configure_cloud()
        self.paid_budget()
        self.handler = lambda request: httpx.Response(200, json={"choices": [{"message": {"content": "Test response"}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 2, "prompt_tokens_details": {"cached_tokens": 4}}})
        result = await self.router.generate("question", policy="MANUAL", provider="openai", model="test-discovered")
        self.assertEqual(result["ledger"]["cache_savings_microusd"], 2)
        self.assertEqual(self.router.ledger.summary()["month"]["cache_savings_microusd"], 2)

    async def test_six_role_council_partial_failure_and_real_evidence_receipt(self):
        def handler(request):
            body = json.loads(request.content)
            prompt = body["prompt"]
            if "ROLE_TASK: Find concrete contradictions" in prompt:
                return httpx.Response(503)
            answer = json.dumps({"verdict": "IMPROVE", "decision": "Test concise decision; more evidence needed", "evidence": ["memory:test-reference"]})
            return httpx.Response(200, json={"model": body["model"], "response": answer, "done": True, "prompt_eval_count": 10, "eval_count": 7})
        self.handler = handler
        result = await V101Council(self.store, self.router).run("Design a project", "STATED user evidence")
        self.assertEqual([row["role"] for row in result["roles"]], list(ROLES))
        self.assertEqual(result["status"], "PARTIAL")
        self.assertEqual(result["verdict"], "IMPROVE")
        self.assertIn(result["verdict"], VERDICTS)
        self.assertTrue(result["available"])
        self.assertTrue(result["errors"])
        self.assertTrue(self.store.verify_evidence()["ok"])
        receipt = self.store.one("SELECT * FROM receipts WHERE id=?", (result["receipt"]["id"],))
        self.assertEqual(receipt["status"], "PARTIAL")
        self.assertEqual(self.store.one("SELECT COUNT(*) AS n FROM council_votes")["n"], 6)
        self.assertEqual(len(result["models"]), 3)
        self.assertNotIn("chain-of-thought", result["text"])

    async def test_council_no_model_never_fabricates_watch_or_verified_receipt(self):
        result = await V101Council(self.store, self.router).run("Question")
        self.assertFalse(result["available"])
        self.assertIsNone(result["verdict"])
        self.assertEqual(result["text"], "")
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertEqual(result["receipt"]["status"], "UNAVAILABLE")
        self.assertTrue(all(not role["available"] for role in result["roles"]))
        self.assertTrue(self.store.verify_evidence()["ok"])


if __name__ == "__main__":
    unittest.main()
