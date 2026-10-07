"""V101 provider-neutral inference, auditable routing and real bounded streaming.

Cloud inference is optional BYOK. Provider configuration contains credential ENV
NAMES only. Every remote request resolves public addresses and pins its peer IP.
"""
from __future__ import annotations

import asyncio
import codecs
import copy
import decimal
import hashlib
import ipaddress
import json
import math
import os
import re
import socket
import time
import uuid
from collections.abc import AsyncIterator
from typing import Any, Protocol
from urllib.parse import quote, urlsplit, urlunsplit

import httpx

from .models import MAX_EMBED_TEXT, MAX_OUTPUT, MAX_PROMPT, MAX_SYSTEM, _local_url, valid_vector

SCHEMA = """
CREATE TABLE IF NOT EXISTS providers(id TEXT PRIMARY KEY,family TEXT NOT NULL,kind TEXT NOT NULL CHECK(kind IN ('LOCAL','CLOUD')),
 endpoint TEXT,enabled INTEGER NOT NULL DEFAULT 0,credential_env TEXT,config_json TEXT NOT NULL,created_at REAL NOT NULL,updated_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS models(provider_id TEXT NOT NULL REFERENCES providers(id),model_id TEXT NOT NULL,metadata_json TEXT NOT NULL,
 discovered_at REAL NOT NULL,PRIMARY KEY(provider_id,model_id));
CREATE TABLE IF NOT EXISTS model_health(provider_id TEXT PRIMARY KEY REFERENCES providers(id),status TEXT NOT NULL,details_json TEXT NOT NULL,checked_at REAL NOT NULL);
"""

POLICIES = frozenset({"LOCAL_ONLY", "FREE_ONLY", "ZERO_SPEND_AUTO", "QUALITY_FIRST", "SPEED_FIRST", "PRIVACY_FIRST",
                      "CODING", "RESEARCH", "VISION", "LONG_CONTEXT", "MANUAL", "COUNCIL"})
_ENV = re.compile(r"[A-Z][A-Z0-9_]{0,99}\Z")

# Models are discovered/configured; this catalog contains API addresses, never invented model IDs.
CATALOG = {
    "ollama": ("ollama", "LOCAL", "http://127.0.0.1:11434", "", ()),
    "lmstudio": ("openai", "LOCAL", "http://127.0.0.1:8080", "", ()),
    "llama_cpp": ("openai", "LOCAL", "http://127.0.0.1:8081", "", ()),
    "openai": ("openai", "CLOUD", "https://api.openai.com/v1", "OPENAI_API_KEY", ("api.openai.com",)),
    "anthropic": ("anthropic", "CLOUD", "https://api.anthropic.com/v1", "ANTHROPIC_API_KEY", ("api.anthropic.com",)),
    "gemini": ("gemini", "CLOUD", "https://generativelanguage.googleapis.com/v1beta", "GEMINI_API_KEY", ("generativelanguage.googleapis.com",)),
    "xai": ("openai", "CLOUD", "https://api.x.ai/v1", "XAI_API_KEY", ("api.x.ai",)),
    "deepseek": ("openai", "CLOUD", "https://api.deepseek.com/v1", "DEEPSEEK_API_KEY", ("api.deepseek.com",)),
    "qwen": ("openai", "CLOUD", "https://dashscope-intl.aliyuncs.com/compatible-mode/v1", "DASHSCOPE_API_KEY", ("dashscope-intl.aliyuncs.com", "dashscope.aliyuncs.com")),
    "moonshot": ("openai", "CLOUD", "https://api.moonshot.ai/v1", "MOONSHOT_API_KEY", ("api.moonshot.ai", "api.moonshot.cn")),
    "zhipu": ("openai", "CLOUD", "https://open.bigmodel.cn/api/paas/v4", "ZHIPU_API_KEY", ("open.bigmodel.cn",)),
    "minimax": ("openai", "CLOUD", "https://api.minimax.io/v1", "MINIMAX_API_KEY", ("api.minimax.io",)),
    "mistral": ("openai", "CLOUD", "https://api.mistral.ai/v1", "MISTRAL_API_KEY", ("api.mistral.ai",)),
    "openrouter": ("openai", "CLOUD", "https://openrouter.ai/api/v1", "OPENROUTER_API_KEY", ("openrouter.ai",)),
    "huggingface": ("openai", "CLOUD", "https://router.huggingface.co/v1", "HF_TOKEN", ("router.huggingface.co",)),
    "generic_cloud": ("openai", "CLOUD", "", "DANI_GENERIC_API_KEY", ()),
}


class ExchangeError(ValueError):
    def __init__(self, code: str, message: str, *, status: int | None = None, retry_after: int | None = None):
        super().__init__(message)
        self.code, self.status, self.retry_after = code, status, retry_after


class ModelProvider(Protocol):
    async def discover_models(self) -> dict: ...
    async def healthcheck(self) -> dict: ...
    def capabilities(self) -> dict: ...
    def estimate_cost(self, model: str, prompt: str, system: str = "", max_output_tokens: int = 1024) -> dict: ...
    async def generate(self, model: str, prompt: str, system: str = "", max_output_tokens: int = 1024, request_id: str | None = None) -> dict: ...
    def stream(self, model: str, prompt: str, system: str = "", max_output_tokens: int = 1024, request_id: str | None = None) -> AsyncIterator[dict]: ...
    async def cancel(self, request_id: str) -> dict: ...


def _dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _model_id(value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 300 or any(ord(c) < 32 for c in value):
        raise ExchangeError("INVALID_INPUT", "Model ID must be nonempty bounded text")
    return value


def _request_input(prompt: str, system: str, maximum: int):
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > MAX_PROMPT:
        raise ExchangeError("INVALID_INPUT", f"Prompt must contain 1..{MAX_PROMPT} characters")
    if not isinstance(system, str) or len(system) > MAX_SYSTEM:
        raise ExchangeError("INVALID_INPUT", f"System prompt exceeds {MAX_SYSTEM} characters")
    if isinstance(maximum, bool) or not isinstance(maximum, int) or not 1 <= maximum <= 8192:
        raise ExchangeError("INVALID_INPUT", "Output token limit must be 1..8192")


def _error(exc: Exception, provider: str, model: str | None = None) -> dict:
    # Never include provider error bodies, credentials, request URLs or headers.
    if isinstance(exc, ExchangeError):
        code, message = exc.code, str(exc)
    elif isinstance(exc, (TimeoutError, httpx.TimeoutException)):
        code, message = "TIMEOUT", "Provider exceeded the bounded request deadline"
    elif isinstance(exc, httpx.HTTPError):
        code, message = "PROVIDER_DOWN", "Provider connection failed"
    else:
        code, message = "INVALID_RESPONSE", "Provider returned an invalid response"
    result = {"provider": provider, "model": model, "kind": code, "error": message[:300]}
    if isinstance(exc, ExchangeError) and exc.retry_after is not None:
        result["retry_after_seconds"] = exc.retry_after
    return result


def _local_endpoint(endpoint: str, family: str) -> str:
    try:
        parsed = urlsplit(endpoint)
        if family == "openai" and parsed.path.rstrip("/") == "/v1":
            endpoint = urlunsplit((parsed.scheme, parsed.netloc, "", parsed.query, parsed.fragment))
        return _local_url(endpoint)
    except (ValueError, TypeError) as exc:
        raise ExchangeError("NETWORK_POLICY", "Local provider endpoint must be HTTP(S) loopback with an optional /v1 path") from exc


def _cloud_url(endpoint: str, allowed_hosts: list[str] | tuple[str, ...]) -> str:
    try:
        if not isinstance(endpoint, str) or any(ord(char) < 32 for char in endpoint):
            raise ValueError("Cloud endpoints must be text without control characters")
        parsed = urlsplit(endpoint)
        host = (parsed.hostname or "").lower().rstrip(".")
        if parsed.scheme != "https" or not host or parsed.port not in {None, 443}:
            raise ValueError("Cloud endpoints require HTTPS on the standard port")
        if parsed.username is not None or parsed.password is not None or parsed.query or parsed.fragment:
            raise ValueError("Cloud endpoint credentials, query and fragment are forbidden")
        if host not in allowed_hosts or host != parsed.hostname:
            raise ValueError("Cloud endpoint must exactly match an authorized canonical hostname")
        try:
            ipaddress.ip_address(host)
        except ValueError:
            pass
        else:
            raise ValueError("Cloud endpoint must use an authorized DNS hostname")
        if any(piece == ".." for piece in parsed.path.split("/")) or "\\" in endpoint:
            raise ValueError("Invalid cloud endpoint path")
        return urlunsplit(("https", host, parsed.path.rstrip("/"), "", ""))
    except (ValueError, TypeError) as exc:
        raise ExchangeError("NETWORK_POLICY", str(exc)) from exc


class ProviderAdapter:
    """Actual Ollama, OpenAI-compatible, Anthropic and Gemini wire handlers."""
    def __init__(self, exchange: "Exchange", record: dict):
        self.exchange, self.record = exchange, record
        self.id, self.family, self.kind = record["id"], record["family"], record["kind"]
        self.config = json.loads(record["config_json"])

    def configuration_status(self) -> str:
        if not self.record["enabled"] or not self.record["endpoint"]:
            return "UNCONFIGURED"
        if self.kind == "CLOUD" and not os.environ.get(self.record["credential_env"] or ""):
            return "UNCONFIGURED"
        return "CONFIGURED"

    def capabilities(self) -> dict:
        return {"generate": True, "stream": True, "cancel": True, "discover_models": True,
                "embeddings": self.kind == "LOCAL" and self.family in {"ollama", "openai"}, "kind": self.kind,
                "status": self.configuration_status(), "vision": "MODEL_DEPENDENT", "tools": False,
                "cancel_semantics": "local request cancellation; remote billing may continue" if self.kind == "CLOUD" else "local request cancellation"}

    def model_metadata(self, model: str) -> dict:
        row = self.exchange.store.one("SELECT metadata_json FROM models WHERE provider_id=? AND model_id=?", (self.id, model))
        return json.loads(row["metadata_json"]) if row else {}

    def estimate_cost(self, model: str, prompt: str, system: str = "", max_output_tokens: int = 1024) -> dict:
        _request_input(prompt, system, max_output_tokens)
        tokens = len(prompt.encode("utf-8")) + len(system.encode("utf-8")) + 1024  # Conservative token/format upper bound.
        local = self.kind == "LOCAL"
        free = bool(self.config.get("legitimate_free_quota")) and self.config.get("free_expires_at", 0) > time.time() and self.config.get("free_remaining_tokens", 0) >= tokens + max_output_tokens
        pricing = self.model_metadata(model).get("pricing", {})
        if local or free:
            cost = 0
        elif all(isinstance(pricing.get(key), int) and not isinstance(pricing.get(key), bool) and pricing[key] >= 0
                 for key in ("input_microusd_per_million", "output_microusd_per_million")):
            numerator = tokens * pricing["input_microusd_per_million"] + max_output_tokens * pricing["output_microusd_per_million"]
            cost = (numerator + 999999) // 1000000
            # An explicitly zero-priced commercial model still requires a documented free quota.
            if cost == 0:
                cost = None
        else:
            cost = None
        return {"estimated_microusd": cost, "input_token_upper_bound": tokens, "output_token_limit": max_output_tokens,
                "local": local, "free": free, "basis": "local_compute" if local else "owner_configured_free_quota" if free else "owner_configured_integer_rates" if cost is not None else "UNKNOWN"}

    def actual_cost(self, model: str, usage: dict) -> int | None:
        if self.kind == "LOCAL":
            return 0
        if not usage.get("known"):
            return None
        pricing = self.model_metadata(model).get("pricing", {})
        rates = [pricing.get(key) for key in ("input_microusd_per_million", "output_microusd_per_million")]
        if any(isinstance(x, bool) or not isinstance(x, int) or x < 0 for x in rates):
            return None
        cached = min(usage.get("cached_tokens") or 0, usage.get("input_tokens") or 0)
        cached_rate = pricing.get("cached_microusd_per_million", rates[0])
        if isinstance(cached_rate, bool) or not isinstance(cached_rate, int) or not 0 <= cached_rate <= rates[0]:
            cached_rate = rates[0]
        numerator = (usage.get("input_tokens", 0) - cached) * rates[0] + cached * cached_rate + usage.get("output_tokens", 0) * rates[1]
        return (numerator + 999999) // 1000000

    def _rate_limit_failure(self, exc: Exception):
        if isinstance(exc, ExchangeError) and exc.code == "RATE_LIMIT" and exc.status == 429:
            self.exchange.store.execute("INSERT INTO model_health(provider_id,status,details_json,checked_at) VALUES(?,?,?,?) "
                                        "ON CONFLICT(provider_id) DO UPDATE SET status=excluded.status,details_json=excluded.details_json,checked_at=excluded.checked_at",
                                        (self.id, "DOWN", _dump({"cooldown_until": time.time() + (exc.retry_after or 60), "error": "RATE_LIMIT"}), time.time()))

    def _headers(self) -> dict:
        health = self.exchange.store.one("SELECT details_json FROM model_health WHERE provider_id=?", (self.id,))
        if health:
            remaining = (json.loads(health["details_json"]).get("cooldown_until") or 0) - time.time()
            if remaining > 0:
                raise ExchangeError("RATE_LIMIT", "Provider retry-after cooldown is active", retry_after=max(1, math.ceil(remaining)))
        if self.configuration_status() != "CONFIGURED":
            raise ExchangeError("UNCONFIGURED", "Provider endpoint/enablement/credential is not configured")
        headers = {"accept": "application/json", "content-type": "application/json"}
        if self.kind == "CLOUD":
            key = os.environ.get(self.record["credential_env"] or "")
            if not key:
                raise ExchangeError("UNCONFIGURED", "Provider credential is absent")
            if self.family == "anthropic":
                headers.update({"x-api-key": key, "anthropic-version": "2023-06-01"})
            elif self.family == "gemini":
                headers["x-goog-api-key"] = key
            else:
                headers["authorization"] = "Bearer " + key
        return headers

    async def _target(self, path: str) -> tuple[str, dict, dict]:
        headers = self._headers()
        endpoint = self.record["endpoint"]
        if self.kind == "LOCAL":
            endpoint = _local_endpoint(endpoint, self.family)
            if self.family == "openai":
                endpoint += "/v1"
            return endpoint + path, headers, {}
        endpoint = _cloud_url(endpoint, self.config.get("allowed_hosts", []))
        parsed = urlsplit(endpoint + path)
        host = parsed.hostname
        resolver = self.exchange.resolver
        if resolver:
            addresses = await resolver(host)
        else:
            answer = await asyncio.get_running_loop().getaddrinfo(host, 443, type=socket.SOCK_STREAM)
            addresses = list(dict.fromkeys(item[4][0] for item in answer))
        if not addresses or len(addresses) > 32:
            raise ExchangeError("NETWORK_POLICY", "Cloud hostname did not resolve to a bounded public address set")
        for address in addresses:
            try:
                ip = ipaddress.ip_address(address)
            except ValueError as exc:
                raise ExchangeError("NETWORK_POLICY", "Cloud DNS response contains an invalid address") from exc
            if not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_loopback or ip.is_link_local:
                raise ExchangeError("NETWORK_POLICY", "Cloud DNS resolved to a forbidden nonpublic address")
        address = addresses[0]
        authority = f"[{address}]" if ":" in address else address
        headers["host"] = host
        pinned = urlunsplit(("https", authority, parsed.path, parsed.query, ""))
        return pinned, headers, {"sni_hostname": host}

    async def _request(self, method: str, path: str, payload: dict | None = None) -> dict:
        async with asyncio.timeout(self.exchange.timeout):
            url, headers, extensions = await self._target(path)
            self.exchange.store.event("provider.network_request", {"provider": self.id, "method": method, "stream": False})
            async with httpx.AsyncClient(timeout=self.exchange.timeout, trust_env=False, follow_redirects=False,
                                         transport=self.exchange.transport) as client:
                async with client.stream(method, url, json=payload, headers=headers, extensions=extensions) as response:
                    self._check_status(response)
                    body = bytearray()
                    async for chunk in response.aiter_bytes():
                        if len(body) + len(chunk) > self.exchange.max_bytes:
                            raise ExchangeError("RESPONSE_TOO_LARGE", "Provider response exceeded the byte limit")
                        body.extend(chunk)
                    try:
                        data = json.loads(body, parse_float=decimal.Decimal)
                    except (ValueError, UnicodeError, RecursionError) as exc:
                        raise ExchangeError("INVALID_RESPONSE", "Provider did not return bounded JSON") from exc
                    if not isinstance(data, dict) or data.get("error"):
                        raise ExchangeError("INVALID_RESPONSE", "Provider returned an error or invalid JSON object")
                    return data

    def _check_status(self, response: httpx.Response):
        if response.status_code != 200:
            code = "AUTHENTICATION" if response.status_code in {401, 403} else "RATE_LIMIT" if response.status_code == 429 else "REDIRECT_BLOCKED" if 300 <= response.status_code < 400 else "PROVIDER_DOWN"
            retry_after = None
            if code == "RATE_LIMIT":
                raw = response.headers.get("retry-after", "60")
                retry_after = min(86400, max(1, int(raw))) if raw.isdecimal() else 60
            raise ExchangeError(code, f"Provider returned HTTP {response.status_code}", status=response.status_code, retry_after=retry_after)
        length = response.headers.get("content-length", "")
        if length.isdecimal() and int(length) > self.exchange.max_bytes:
            raise ExchangeError("RESPONSE_TOO_LARGE", "Provider response exceeded the byte limit")
        mime = response.headers.get("content-type", "").split(";", 1)[0]
        if mime not in {"application/json", "text/event-stream", "application/x-ndjson", "application/jsonl"}:
            raise ExchangeError("CONTENT_TYPE", "Provider response content type is forbidden")

    async def discover_models(self) -> dict:
        try:
            path = "/api/tags" if self.family == "ollama" else "/models"
            data = await self._request("GET", path)
            raw = data.get("models", []) if self.family in {"ollama", "gemini"} else data.get("data", [])
            if not isinstance(raw, list) or len(raw) > 5000:
                raise ExchangeError("INVALID_RESPONSE", "Provider model discovery is invalid or unbounded")
            discovered = []
            for row in raw:
                if not isinstance(row, dict):
                    continue
                name = row.get("name") if self.family in {"ollama", "gemini"} else row.get("id")
                try:
                    name = _model_id(name)
                except ExchangeError:
                    continue
                old = self.model_metadata(name)
                metadata = {**old, "discovered": True}
                if self.family == "gemini":
                    metadata.update(context_tokens=row.get("inputTokenLimit"), output_tokens=row.get("outputTokenLimit"),
                                    supported_methods=row.get("supportedGenerationMethods", []))
                elif self.family == "ollama":
                    metadata["digest"] = row.get("digest")
                discovered.append({"id": name, "metadata": metadata})
            self.exchange._put_models(self.id, discovered)
            return {"available": True, "provider": self.id, "models": discovered, "errors": []}
        except (ExchangeError, httpx.HTTPError, TimeoutError, OSError, ValueError, TypeError) as exc:
            self._rate_limit_failure(exc)
            return {"available": False, "provider": self.id, "models": [], "errors": [_error(exc, self.id)]}

    async def healthcheck(self) -> dict:
        previous = self.exchange.store.one("SELECT details_json FROM model_health WHERE provider_id=?", (self.id,))
        cooldown = (json.loads(previous["details_json"]).get("cooldown_until") or 0) if previous else 0
        if cooldown > time.time():
            result = {"available": False, "provider": self.id, "status": "DOWN", "models": [], "cooldown_until": cooldown,
                      "errors": [{"kind": "RATE_LIMIT", "error": "Provider retry-after cooldown is active", "retry_after_seconds": max(1, math.ceil(cooldown - time.time()))}]}
        elif self.configuration_status() == "UNCONFIGURED":
            result = {"available": False, "provider": self.id, "status": "UNCONFIGURED", "errors": [], "models": []}
        else:
            result = await self.discover_models()
            result["status"] = "UP" if result["available"] else "DOWN"
            previous = self.exchange.store.one("SELECT details_json FROM model_health WHERE provider_id=?", (self.id,))
            cooldown = (json.loads(previous["details_json"]).get("cooldown_until") or 0) if previous else 0
            if cooldown > time.time():
                result["cooldown_until"] = cooldown
        self.exchange.store.execute("INSERT INTO model_health(provider_id,status,details_json,checked_at) VALUES(?,?,?,?) "
                                    "ON CONFLICT(provider_id) DO UPDATE SET status=excluded.status,details_json=excluded.details_json,checked_at=excluded.checked_at",
                                    (self.id, result["status"], _dump(result), time.time()))
        return result

    def _payload(self, model: str, prompt: str, system: str, maximum: int, streaming: bool) -> tuple[str, dict]:
        _model_id(model)
        _request_input(prompt, system, maximum)
        if self.family == "ollama":
            return "/api/generate", {"model": model, "prompt": prompt, "system": system, "stream": streaming, "keep_alive": "0s",
                                     "options": {"temperature": 0.2, "num_predict": maximum, "num_ctx": 8192}}
        if self.family == "anthropic":
            return "/messages", {"model": model, "max_tokens": maximum, "system": system,
                                 "messages": [{"role": "user", "content": prompt}], "stream": streaming}
        if self.family == "gemini":
            name = model.removeprefix("models/")
            # Encode ID as one path segment; model names cannot supply arbitrary endpoints.
            path = "/models/" + quote(name, safe="") + (":streamGenerateContent?alt=sse" if streaming else ":generateContent")
            payload = {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": {"maxOutputTokens": maximum}}
            if system:
                payload["systemInstruction"] = {"parts": [{"text": system}]}
            return path, payload
        messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
        metadata = self.model_metadata(model)
        token_parameter = metadata.get("max_output_parameter", "max_completion_tokens" if self.id == "openai" else "max_tokens")
        if token_parameter not in {"max_tokens", "max_completion_tokens"}:
            raise ExchangeError("INVALID_INPUT", "Configured output-token parameter is unsupported")
        payload = {"model": model, "messages": messages, token_parameter: maximum, "stream": streaming}
        if streaming and metadata.get("include_stream_usage") is not False:
            payload["stream_options"] = {"include_usage": True}
        return "/chat/completions", payload

    @staticmethod
    def _usage(data: dict, family: str) -> dict:
        source = data if family == "ollama" else data.get("usageMetadata", {}) if family == "gemini" else data.get("usage", {})
        if not isinstance(source, dict):
            source = {}
        names = ("prompt_eval_count", "eval_count") if family == "ollama" else ("promptTokenCount", "candidatesTokenCount") if family == "gemini" else ("input_tokens", "output_tokens") if family == "anthropic" else ("prompt_tokens", "completion_tokens")
        def count(value):
            return value if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 100_000_000 else None
        details = source.get("prompt_tokens_details", {})
        cached = source.get("cache_read_input_tokens", source.get("cachedContentTokenCount", details.get("cached_tokens", 0) if isinstance(details, dict) else 0))
        result = {"input_tokens": count(source.get(names[0])), "output_tokens": count(source.get(names[1])),
                  "cached_tokens": count(cached), "known": count(source.get(names[0])) is not None and count(source.get(names[1])) is not None}
        if "cost" in source and not isinstance(source["cost"], bool):
            try:
                amount = decimal.Decimal(str(source["cost"]))
                if amount.is_finite() and 0 <= amount <= decimal.Decimal("9223372036854"):
                    result["provider_reported_cost_microusd"] = int((amount * 1000000).to_integral_value(rounding=decimal.ROUND_CEILING))
            except decimal.InvalidOperation:
                pass
        return result

    def _normalize(self, data: dict, model: str, request_id: str, latency: float) -> dict:
        if self.family == "ollama":
            text, actual = data.get("response"), data.get("model", model)
            if data.get("done") is False:
                raise ExchangeError("INCOMPLETE", "Local provider returned an incomplete response")
        elif self.family == "anthropic":
            text = "".join(item.get("text", "") for item in data.get("content", []) if isinstance(item, dict) and item.get("type") == "text")
            actual = data.get("model", model)
        elif self.family == "gemini":
            choices = data.get("candidates", [])
            text = "".join(item.get("text", "") for item in choices[0].get("content", {}).get("parts", []) if isinstance(item, dict)) if choices else ""
            actual = data.get("modelVersion", model)
        else:
            choices = data.get("choices", [])
            text = choices[0].get("message", {}).get("content", "") if choices else ""
            actual = data.get("model", model)
        if not isinstance(text, str) or not text.strip() or len(text) > MAX_OUTPUT:
            raise ExchangeError("INVALID_RESPONSE", "Provider returned empty, invalid or oversized text")
        actual = _model_id(actual)
        return {"available": True, "provider": self.id, "model": actual, "requested_model": model, "text": text,
                "request_id": request_id, "usage": self._usage(data, self.family), "latency_ms": round(latency * 1000), "errors": [],
                "runtime": self.family, "local": self.kind == "LOCAL"}

    async def generate(self, model: str, prompt: str, system: str = "", max_output_tokens: int = 1024, request_id: str | None = None) -> dict:
        request_id = request_id or uuid.uuid4().hex
        started = time.monotonic()
        self.exchange._start(request_id)
        try:
            self.exchange._inference_gate(self, model, request_id)
            path, payload = self._payload(model, prompt, system, max_output_tokens, False)
            result = self._normalize(await self._request("POST", path, payload), model, request_id, time.monotonic() - started)
            self.exchange.store.event("model.generated", {"request_id": request_id, "provider": self.id, "model": result["model"],
                                      "latency_ms": result["latency_ms"], "usage": result["usage"], "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest()})
            return result
        except (ExchangeError, httpx.HTTPError, TimeoutError, OSError, ValueError, TypeError, KeyError, IndexError) as exc:
            self._rate_limit_failure(exc)
            error = _error(exc, self.id, model)
            self.exchange.store.event("model.failed", {"request_id": request_id, "provider": self.id, "kind": error["kind"]})
            return {"available": False, "provider": self.id, "model": None, "requested_model": model, "text": "", "request_id": request_id,
                    "usage": {"known": False}, "latency_ms": round((time.monotonic() - started) * 1000), "errors": [error]}
        finally:
            self.exchange.active.pop(request_id, None)
            self.exchange.permits.pop(request_id, None)

    async def _wire_events(self, path: str, payload: dict) -> AsyncIterator[dict | str]:
        async with asyncio.timeout(self.exchange.timeout):
            url, headers, extensions = await self._target(path)
            headers["accept"] = "application/x-ndjson" if self.family == "ollama" else "text/event-stream"
            self.exchange.store.event("provider.network_request", {"provider": self.id, "method": "POST", "stream": True})
            async with httpx.AsyncClient(timeout=self.exchange.timeout, trust_env=False, follow_redirects=False,
                                         transport=self.exchange.transport) as client:
                async with client.stream("POST", url, json=payload, headers=headers, extensions=extensions) as response:
                    self._check_status(response)
                    decoder = codecs.getincrementaldecoder("utf-8")("strict")
                    buffer, total, event_lines = "", 0, []
                    empty = object()
                    def parse_line(line):
                        line = line.rstrip("\r")
                        if self.family == "ollama":
                            return json.loads(line, parse_float=decimal.Decimal) if line.strip() else empty
                        if line.startswith("data:"):
                            event_lines.append(line[5:].lstrip(" "))
                            return empty
                        if line or not event_lines:
                            return empty
                        event = "\n".join(event_lines).strip()
                        event_lines.clear()
                        return "DONE" if event == "[DONE]" else json.loads(event, parse_float=decimal.Decimal) if event else empty
                    async for chunk in response.aiter_bytes():
                        total += len(chunk)
                        if total > self.exchange.max_bytes:
                            raise ExchangeError("RESPONSE_TOO_LARGE", "Provider stream exceeded the byte limit")
                        buffer += decoder.decode(chunk)
                        while "\n" in buffer:
                            line, buffer = buffer.split("\n", 1)
                            value = parse_line(line)
                            if value is not empty:
                                yield value
                    buffer += decoder.decode(b"", final=True)
                    if buffer:
                        value = parse_line(buffer)
                        if value is not empty:
                            yield value
                    if self.family != "ollama":
                        value = parse_line("")
                        if value is not empty:
                            yield value

    async def stream(self, model: str, prompt: str, system: str = "", max_output_tokens: int = 1024, request_id: str | None = None) -> AsyncIterator[dict]:
        request_id = request_id or uuid.uuid4().hex
        self.exchange._start(request_id)
        started = time.monotonic()
        text, completed, usage = "", False, {"known": False}
        actual = model
        try:
            self.exchange._inference_gate(self, model, request_id)
            path, payload = self._payload(model, prompt, system, max_output_tokens, True)
            async for data in self._wire_events(path, payload):
                if data == "DONE":
                    completed = True
                    continue
                if not isinstance(data, dict) or data.get("error") or data.get("type") == "error":
                    raise ExchangeError("INVALID_RESPONSE", "Provider stream returned an error event")
                delta = ""
                if self.family == "ollama":
                    delta, completed = data.get("response", ""), bool(data.get("done")) or completed
                    actual = data.get("model", actual)
                    if completed:
                        usage = self._usage(data, self.family)
                elif self.family == "anthropic":
                    if data.get("type") == "message_start":
                        message = data.get("message", {})
                        actual = message.get("model", actual)
                        usage = self._usage(message, self.family)
                    elif data.get("type") == "content_block_delta":
                        delta = data.get("delta", {}).get("text", "")
                    elif data.get("type") == "message_delta":
                        update = data.get("usage", {})
                        if "output_tokens" in update:
                            usage = self._usage({"usage": {"input_tokens": usage.get("input_tokens"), "output_tokens": update["output_tokens"], "cache_read_input_tokens": usage.get("cached_tokens")}}, self.family)
                    completed = completed or data.get("type") == "message_stop"
                elif self.family == "gemini":
                    choices = data.get("candidates", [])
                    if choices:
                        delta = "".join(part.get("text", "") for part in choices[0].get("content", {}).get("parts", []) if isinstance(part, dict))
                        completed = completed or bool(choices[0].get("finishReason"))
                    actual = data.get("modelVersion", actual)
                    if data.get("usageMetadata"):
                        usage = self._usage(data, self.family)
                else:
                    choices = data.get("choices", [])
                    if choices:
                        delta = choices[0].get("delta", {}).get("content", "") or ""
                        completed = completed or bool(choices[0].get("finish_reason"))
                    actual = data.get("model", actual)
                    if data.get("usage"):
                        usage = self._usage(data, self.family)
                if not isinstance(delta, str) or len(text) + len(delta) > MAX_OUTPUT:
                    raise ExchangeError("INVALID_RESPONSE", "Provider stream returned oversized or invalid text")
                if delta:
                    text += delta
                    yield {"type": "delta", "request_id": request_id, "provider": self.id, "model": actual, "text": delta}
            if not completed or not text.strip():
                raise ExchangeError("INCOMPLETE", "Provider stream ended without an actual complete response")
            result = {"available": True, "provider": self.id, "model": _model_id(actual), "requested_model": model,
                      "text": text, "request_id": request_id, "usage": usage, "latency_ms": round((time.monotonic() - started) * 1000),
                      "errors": [], "streamed": True, "local": self.kind == "LOCAL"}
            self.exchange.store.event("model.streamed", {"request_id": request_id, "provider": self.id, "model": result["model"], "usage": usage})
            yield {"type": "completed", "request_id": request_id, "result": result}
        except (ExchangeError, httpx.HTTPError, TimeoutError, OSError, ValueError, TypeError, KeyError, IndexError) as exc:
            self._rate_limit_failure(exc)
            self.exchange.store.event("model.stream_failed", {"request_id": request_id, "provider": self.id, "kind": _error(exc, self.id)["kind"]})
            yield {"type": "failed", "request_id": request_id, "result": {"available": False, "provider": self.id, "model": None,
                   "text": "", "partial_text": text, "usage": usage, "latency_ms": round((time.monotonic() - started) * 1000), "errors": [_error(exc, self.id, model)]}}
        finally:
            self.exchange.active.pop(request_id, None)
            self.exchange.permits.pop(request_id, None)

    async def cancel(self, request_id: str) -> dict:
        return await self.exchange.cancel(request_id)

    async def embed(self, text: str, model: str) -> dict:
        if self.kind != "LOCAL":
            return {"available": False, "model": None, "vector": [], "errors": [{"kind": "PRIVACY_POLICY", "error": "Memory embeddings are local-only"}]}
        if not isinstance(text, str) or not text.strip() or len(text) > MAX_EMBED_TEXT:
            raise ExchangeError("INVALID_INPUT", "Embedding text exceeds the local input bound")
        try:
            if self.family == "ollama":
                data = await self._request("POST", "/api/embed", {"model": model, "input": text, "truncate": False, "keep_alive": "0s"})
                embeddings = data.get("embeddings", [])
                raw = embeddings[0] if len(embeddings) == 1 else None
            else:
                data = await self._request("POST", "/embeddings", {"model": model, "input": text})
                embeddings = data.get("data", [])
                raw = embeddings[0].get("embedding") if len(embeddings) == 1 else None
            vector = valid_vector(raw)
            if vector is None:
                raise ExchangeError("INVALID_RESPONSE", "Local embedding response is invalid")
            return {"available": True, "provider": self.id, "model": data.get("model", model), "vector": vector, "errors": []}
        except (ExchangeError, httpx.HTTPError, TimeoutError, OSError, ValueError, TypeError, KeyError, IndexError) as exc:
            return {"available": False, "provider": self.id, "model": model, "vector": [], "errors": [_error(exc, self.id, model)]}


class Exchange:
    def __init__(self, store: Any, settings: Any, *, transport: httpx.AsyncBaseTransport | None = None, resolver=None):
        self.store, self.settings, self.transport, self.resolver = store, settings, transport, resolver
        self.timeout = min(300.0, float(settings.model_timeout))
        self.max_bytes = min(2_000_000, int(settings.max_bytes))
        if not math.isfinite(self.timeout) or self.timeout <= 0:
            raise ExchangeError("INVALID_INPUT", "Provider timeout must be finite and positive")
        self.active: dict[str, asyncio.Task] = {}
        self.permits: dict[str, str] = {}
        with store.connect() as connection:
            connection.executescript(SCHEMA)
            for identity, (family, kind, endpoint, env, hosts) in CATALOG.items():
                if identity == "ollama":
                    endpoint = settings.ollama_url
                elif identity == "lmstudio":
                    endpoint = getattr(settings, "local_model_url", endpoint)
                elif identity == "llama_cpp":
                    endpoint = os.environ.get("DANI_LLAMA_CPP_URL", endpoint)
                config = {"allowed_hosts": list(hosts), "priority": 100, "legitimate_free_quota": False,
                          "free_remaining_tokens": 0, "free_expires_at": 0}
                connection.execute("INSERT OR IGNORE INTO providers VALUES(?,?,?,?,?,?,?,?,?)",
                                   (identity, family, kind, endpoint, int(kind == "LOCAL"), env, _dump(config), time.time(), time.time()))
        # Existing explicit V100 configured local model IDs are retained, never invented for cloud providers.
        if not store.one("SELECT model_id FROM models WHERE provider_id='ollama' LIMIT 1"):
            self._put_models("ollama", [{"id": name, "metadata": {"configuration_source": "owner_local_settings", "priority": index}} for index, name in enumerate(settings.models)])

    def _start(self, request_id: str):
        if not isinstance(request_id, str) or not request_id or len(request_id) > 128 or request_id in self.active:
            raise ExchangeError("INVALID_INPUT", "Inference request ID is invalid or already active")
        self.active[request_id] = asyncio.current_task()

    def _authorize(self, reservation: dict, request_id: str | None = None) -> str:
        identity = request_id or uuid.uuid4().hex
        if not isinstance(identity, str) or not identity or len(identity) > 128 or identity in self.active or identity in self.permits:
            raise ExchangeError("INVALID_INPUT", "Inference request ID is already in use")
        self.permits[identity] = reservation["id"]
        return identity

    def _inference_gate(self, adapter: ProviderAdapter, model: str, request_id: str):
        if adapter.kind == "LOCAL":
            return
        reservation_id = self.permits.get(request_id)
        row = self.store.one("SELECT * FROM reservations WHERE id=?", (reservation_id,)) if reservation_id else None
        if not row or row["status"] != "RESERVED" or row["provider"] != adapter.id or row["model"] != model:
            raise ExchangeError("POLICY_GATE", "Cloud inference requires ExchangeRouter and a valid cost reservation")

    def adapter(self, provider_id: str) -> ProviderAdapter:
        record = self.store.one("SELECT * FROM providers WHERE id=?", (provider_id,))
        if not record:
            raise ExchangeError("INVALID_INPUT", "Unknown provider")
        return ProviderAdapter(self, record)

    def list_providers(self) -> list[dict]:
        result = []
        for record in self.store.all("SELECT * FROM providers ORDER BY kind DESC,id"):
            adapter = ProviderAdapter(self, record)
            model_rows = self.store.all("SELECT model_id,metadata_json FROM models WHERE provider_id=? ORDER BY model_id", (record["id"],))
            health = self.store.one("SELECT status,checked_at,details_json FROM model_health WHERE provider_id=?", (record["id"],))
            if health:
                details = json.loads(health.pop("details_json"))
                health["cooldown_until"] = details.get("cooldown_until")
            config = json.loads(record["config_json"])
            result.append({"id": record["id"], "family": record["family"], "kind": record["kind"], "endpoint": record["endpoint"],
                           "enabled": bool(record["enabled"]), "credential_env": record["credential_env"], "status": adapter.configuration_status(),
                           "health": health or {"status": "UNVERIFIED", "checked_at": None}, "capabilities": adapter.capabilities(),
                           "models": [{"id": row["model_id"], "metadata": json.loads(row["metadata_json"])} for row in model_rows],
                           "config": config})
        return result

    def _put_models(self, provider: str, models: list[dict], *, replace: bool = False):
        if not isinstance(models, list) or len(models) > 5000:
            raise ExchangeError("INVALID_INPUT", "Model definitions must be a bounded array")
        prepared = []
        def no_secrets(value):
            if isinstance(value, dict):
                if any(str(key).lower() in {"api_key", "password", "secret", "authorization", "credential_value"} for key in value):
                    raise ExchangeError("INVALID_INPUT", "Secrets are forbidden in model metadata")
                for child in value.values():
                    no_secrets(child)
            elif isinstance(value, list):
                for child in value:
                    no_secrets(child)
        for row in models:
            if not isinstance(row, dict) or set(row) - {"id", "metadata", "pricing"}:
                raise ExchangeError("INVALID_INPUT", "Invalid model definition")
            name = _model_id(row.get("id"))
            metadata = copy.deepcopy(row.get("metadata", {}))
            if not isinstance(metadata, dict):
                raise ExchangeError("INVALID_INPUT", "Invalid model metadata")
            if "pricing" in row:
                metadata["pricing"] = row["pricing"]
            no_secrets(metadata)
            if len(_dump(metadata)) > 16000:
                raise ExchangeError("INVALID_INPUT", "Model metadata exceeds the configured bound")
            pricing = metadata.get("pricing", {})
            if not isinstance(pricing, dict) or any(isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 2**63 - 1
                                                   for value in pricing.values()):
                raise ExchangeError("INVALID_INPUT", "Pricing must contain bounded nonnegative integer microusd rates")
            prepared.append((provider, name, _dump(metadata), time.time()))
        with self.store.connect() as connection:
            if replace:
                connection.execute("DELETE FROM models WHERE provider_id=?", (provider,))
            connection.executemany("INSERT INTO models(provider_id,model_id,metadata_json,discovered_at) VALUES(?,?,?,?) "
                                   "ON CONFLICT(provider_id,model_id) DO UPDATE SET metadata_json=excluded.metadata_json,discovered_at=excluded.discovered_at", prepared)

    def configure(self, provider_id: str, **changes) -> dict:
        adapter = self.adapter(provider_id)
        allowed = {"enabled", "endpoint", "credential_env", "models", "allowed_hosts", "priority", "legitimate_free_quota", "free_remaining_tokens", "free_expires_at"}
        if set(changes) - allowed:
            raise ExchangeError("INVALID_INPUT", "Unknown configuration fields; credentials must remain in environment storage")
        record, config = adapter.record, dict(adapter.config)
        endpoint = changes.get("endpoint", record["endpoint"])
        hosts = changes.get("allowed_hosts", config.get("allowed_hosts", []))
        if adapter.kind == "LOCAL":
            endpoint = _local_endpoint(endpoint, adapter.family)
            if "allowed_hosts" in changes:
                raise ExchangeError("INVALID_INPUT", "Local providers have a distinct loopback policy")
        else:
            if provider_id != "generic_cloud" and hosts != list(CATALOG[provider_id][4]):
                raise ExchangeError("NETWORK_POLICY", "Built-in provider host allowlist cannot be expanded")
            if not isinstance(hosts, list) or len(hosts) > 8 or any(not isinstance(host, str) or not re.fullmatch(r"[a-z0-9.-]+", host) for host in hosts):
                raise ExchangeError("NETWORK_POLICY", "Cloud hosts must be exact lowercase canonical hostnames")
            if endpoint:
                endpoint = _cloud_url(endpoint, hosts)
            config["allowed_hosts"] = hosts
        env = changes.get("credential_env", record["credential_env"])
        if env and (not isinstance(env, str) or not _ENV.fullmatch(env)):
            raise ExchangeError("INVALID_INPUT", "Credential environment NAME is invalid")
        enabled = changes.get("enabled", bool(record["enabled"]))
        if not isinstance(enabled, bool):
            raise ExchangeError("INVALID_INPUT", "Provider enabled must be boolean")
        for key in ("priority", "free_remaining_tokens"):
            if key in changes and (isinstance(changes[key], bool) or not isinstance(changes[key], int) or changes[key] < 0):
                raise ExchangeError("INVALID_INPUT", f"{key} must be a nonnegative integer")
        if "free_expires_at" in changes and (isinstance(changes["free_expires_at"], bool) or not isinstance(changes["free_expires_at"], (int, float)) or not math.isfinite(changes["free_expires_at"])):
            raise ExchangeError("INVALID_INPUT", "Free quota expiry must be finite")
        if "legitimate_free_quota" in changes and not isinstance(changes["legitimate_free_quota"], bool):
            raise ExchangeError("INVALID_INPUT", "Free quota declaration must be explicit boolean")
        for key in ("priority", "legitimate_free_quota", "free_remaining_tokens", "free_expires_at"):
            if key in changes:
                config[key] = changes[key]
        # Validate the complete model configuration before modifying provider enablement.
        if "models" in changes:
            self._put_models(provider_id, changes["models"], replace=True)
        self.store.execute("UPDATE providers SET endpoint=?,enabled=?,credential_env=?,config_json=?,updated_at=? WHERE id=?",
                           (endpoint, int(enabled), env, _dump(config), time.time(), provider_id))
        self.store.event("provider.configured", {"provider": provider_id, "enabled": enabled, "cloud": adapter.kind == "CLOUD", "models_supplied": "models" in changes})
        return next(row for row in self.list_providers() if row["id"] == provider_id)

    async def discover_models(self, provider_id: str) -> dict:
        return await self.adapter(provider_id).discover_models()

    async def healthcheck(self, provider_id: str) -> dict:
        return await self.adapter(provider_id).healthcheck()

    async def health(self) -> dict:
        # Do not probe enabled cloud providers automatically during core boot/status.
        local = [row["id"] for row in self.list_providers() if row["kind"] == "LOCAL" and row["enabled"]]
        results = await asyncio.gather(*(self.healthcheck(identity) for identity in local))
        return {"available": any(row["available"] for row in results), "local": results, "providers": self.list_providers()}

    def capabilities(self, provider_id: str) -> dict:
        return self.adapter(provider_id).capabilities()

    def estimate_cost(self, provider_id: str, model: str, prompt: str, system: str = "", max_output_tokens: int = 1024) -> dict:
        return self.adapter(provider_id).estimate_cost(model, prompt, system, max_output_tokens)

    async def generate(self, provider_id: str, model: str, prompt: str, system: str = "", max_output_tokens: int = 1024, request_id: str | None = None) -> dict:
        return await self.adapter(provider_id).generate(model, prompt, system, max_output_tokens, request_id)

    def stream(self, provider_id: str, model: str, prompt: str, system: str = "", max_output_tokens: int = 1024, request_id: str | None = None) -> AsyncIterator[dict]:
        return self.adapter(provider_id).stream(model, prompt, system, max_output_tokens, request_id)

    async def cancel(self, request_id: str) -> dict:
        task = self.active.get(request_id)
        if task is None:
            return {"request_id": request_id, "status": "NOT_ACTIVE", "cancel_requested": False}
        task.cancel()
        self.store.event("model.cancel_requested", {"request_id": request_id})
        return {"request_id": request_id, "status": "CANCEL_REQUESTED", "cancel_requested": True,
                "warning": "Remote billing may continue after request cancellation"}


class ExchangeRouter:
    def __init__(self, store: Any, settings: Any, exchange: Exchange | None = None):
        from .ledger import Ledger
        self.store, self.settings = store, settings
        self.exchange = exchange or Exchange(store, settings)
        self.ledger = Ledger(store)

    def _candidates(self, policy: str, provider: str | None, model: str | None, role: str) -> list[tuple[dict, dict]]:
        if policy not in POLICIES:
            raise ExchangeError("INVALID_INPUT", "Unknown routing policy")
        if policy == "MANUAL" and (not provider or not model):
            raise ExchangeError("INVALID_INPUT", "Manual routing requires explicit provider and discovered/configured model")
        candidates = []
        for source in self.exchange.list_providers():
            if source["status"] != "CONFIGURED" or (provider and source["id"] != provider) or (source["health"].get("cooldown_until") or 0) > time.time():
                continue
            if policy in {"LOCAL_ONLY", "PRIVACY_FIRST"} and source["kind"] != "LOCAL":
                continue
            for definition in source["models"]:
                if model and definition["id"] != model:
                    continue
                metadata = definition["metadata"]
                if policy == "VISION" and metadata.get("vision") is not True:
                    continue
                candidates.append((source, definition))
        def key(pair):
            source, definition = pair
            metadata = definition["metadata"]
            def numeric(name, default=0):
                value = metadata.get(name, default)
                return value if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else default
            prefer_local = 0 if source["kind"] == "LOCAL" else 1
            specialized = -numeric("quality_score") if policy == "QUALITY_FIRST" else numeric("latency_ms", 1e9) if policy == "SPEED_FIRST" else -numeric("coding_score") if policy == "CODING" else -numeric("research_score") if policy == "RESEARCH" else -numeric("context_tokens") if policy == "LONG_CONTEXT" else 0
            # Explicit quality/speed policies rank configured scores; all still obey budget.
            return (specialized, prefer_local, source["config"].get("priority", 100), numeric("priority", 100), source["id"], definition["id"])
        candidates.sort(key=key)
        # Role rotation preserves actual provider/model identities instead of aliasing one model as a council.
        if policy == "COUNCIL" and candidates:
            offset = {"planner": 0, "researcher": 1, "coder": 2, "critic": 3, "verifier": 4, "judge": 5}.get(role, 0) % len(candidates)
            candidates = candidates[offset:] + candidates[:offset]
        return candidates[:16]

    def _reserve(self, source: dict, definition: dict, prompt: str, system: str, maximum: int, policy: str, mission_id: str, project_id: str) -> tuple[dict, dict]:
        adapter = self.exchange.adapter(source["id"])
        estimate = adapter.estimate_cost(definition["id"], prompt, system, maximum)
        if policy in {"FREE_ONLY", "ZERO_SPEND_AUTO"} and not (estimate["local"] or estimate["free"]):
            raise ExchangeError("ZERO_SPEND", "This routing policy forbids paid or unknown-cost inference")
        reservation = self.ledger.reserve(source["id"], definition["id"], estimate["estimated_microusd"], mission_id, project_id,
                                          local=estimate["local"], free=estimate["free"])
        if estimate["free"]:
            # Atomically consume upper-bound free quota before network I/O; never reuse an uncertain attempt's quota.
            try:
                with self.store.connect() as connection:
                    connection.execute("BEGIN IMMEDIATE")
                    row = connection.execute("SELECT config_json FROM providers WHERE id=?", (source["id"],)).fetchone()
                    config = json.loads(row[0])
                    consumed = estimate["input_token_upper_bound"] + maximum
                    if not config.get("legitimate_free_quota") or config.get("free_expires_at", 0) <= time.time() or config.get("free_remaining_tokens", 0) < consumed:
                        raise ExchangeError("FREE_QUOTA_EXHAUSTED", "Configured free quota no longer covers this request")
                    config["free_remaining_tokens"] -= consumed
                    connection.execute("UPDATE providers SET config_json=?,updated_at=? WHERE id=?", (_dump(config), time.time(), source["id"]))
            except BaseException:
                self.ledger.release(reservation["id"], confirmed_no_charge=True, reason="quota_exhausted_before_call")
                raise
        return reservation, estimate

    def _settle(self, result: dict, source: dict, definition: dict, reservation: dict, estimate: dict) -> dict:
        adapter = self.exchange.adapter(source["id"])
        usage = dict(result.get("usage", {}))
        result["usage_cost_estimate_microusd"] = adapter.actual_cost(definition["id"], usage)
        pricing = definition["metadata"].get("pricing", {})
        for name in ("input_microusd_per_million", "cached_microusd_per_million"):
            if isinstance(pricing.get(name), int) and not isinstance(pricing[name], bool) and pricing[name] >= 0:
                usage[name] = pricing[name]
        reported = usage.get("provider_reported_cost_microusd")
        actual = 0 if estimate["local"] else reported if reported is not None else 0 if estimate["free"] else None
        row = self.ledger.finalize(reservation["id"], usage, actual, result.get("latency_ms", 0))
        if estimate["free"] and reported is not None and reported > 0:
            self.exchange.configure(source["id"], enabled=False, legitimate_free_quota=False, free_remaining_tokens=0)
            result["spend_policy_violation"] = True
            result.setdefault("errors", []).append({"kind": "FREE_QUOTA_CONTRADICTED", "provider": source["id"],
                                                    "error": "Provider reported a real charge despite its configured free quota; provider disabled"})
        return row

    async def generate(self, prompt: str, role: str = "researcher", system: str = "", *, policy: str = "ZERO_SPEND_AUTO",
                       mission_id: str = "", project_id: str = "", provider: str | None = None, model: str | None = None,
                       max_output_tokens: int = 1024, request_id: str | None = None) -> dict:
        from .ledger import BudgetError
        _request_input(prompt, system, max_output_tokens)
        if request_id is not None and (not isinstance(request_id, str) or not request_id or len(request_id) > 128):
            raise ExchangeError("INVALID_INPUT", "Inference request ID is invalid")
        errors, attempts = [], []
        candidates = self._candidates(policy, provider, model, role)
        for source, definition in candidates:
            reservation = None
            try:
                reservation, estimate = self._reserve(source, definition, prompt, system, max_output_tokens, policy, mission_id, project_id)
            except (ExchangeError, BudgetError) as exc:
                errors.append({"provider": source["id"], "model": definition["id"], "kind": getattr(exc, "code", "BUDGET_POLICY"), "error": str(exc)[:300]})
                continue
            try:
                permitted_id = self.exchange._authorize(reservation, request_id)
                result = await self.exchange.generate(source["id"], definition["id"], prompt, system, max_output_tokens, permitted_id)
            except asyncio.CancelledError:
                self.ledger.release(reservation["id"], reason="request_cancelled")
                raise
            if result["available"]:
                ledger_row = self._settle(result, source, definition, reservation, estimate)
                return {**result, "role": role, "policy": policy, "errors": errors + result.get("errors", []),
                        "ledger": ledger_row, "estimated_cost": estimate, "attempts": attempts}
            errors.extend(result.get("errors", []))
            attempts.append({"provider": source["id"], "model": definition["id"], "available": False})
            # A remote request may have reached inference even when the response fails.
            kinds = {entry.get("kind") for entry in result.get("errors", [])}
            confirmed = source["kind"] == "LOCAL" or bool(kinds & {"UNCONFIGURED", "NETWORK_POLICY", "INVALID_INPUT", "AUTHENTICATION", "RATE_LIMIT", "REDIRECT_BLOCKED"})
            released = self.ledger.release(reservation["id"], confirmed_no_charge=confirmed, reason="provider_failure")
            if source["kind"] == "CLOUD" and not confirmed:
                # Avoid multiplying uncertain paid charges through automatic failover.
                errors.append({"kind": "PAID_FAILOVER_BLOCKED", "provider": source["id"], "error": "Remote charge is uncertain; automatic paid failover stopped"})
                break
        if not candidates:
            errors.append({"kind": "UNCONFIGURED", "error": "No configured model satisfies this routing policy"})
        return {"available": False, "provider": None, "model": None, "text": "", "errors": errors,
                "role": role, "policy": policy, "attempts": attempts, "generation_status": "UNAVAILABLE"}

    async def stream(self, prompt: str, role: str = "researcher", system: str = "", *, policy: str = "ZERO_SPEND_AUTO",
                     mission_id: str = "", project_id: str = "", provider: str | None = None, model: str | None = None,
                     max_output_tokens: int = 1024, request_id: str | None = None) -> AsyncIterator[dict]:
        from .ledger import BudgetError
        _request_input(prompt, system, max_output_tokens)
        if request_id is not None and (not isinstance(request_id, str) or not request_id or len(request_id) > 128):
            raise ExchangeError("INVALID_INPUT", "Inference request ID is invalid")
        errors = []
        for source, definition in self._candidates(policy, provider, model, role):
            try:
                reservation, estimate = self._reserve(source, definition, prompt, system, max_output_tokens, policy, mission_id, project_id)
            except (ExchangeError, BudgetError) as exc:
                errors.append({"kind": getattr(exc, "code", "BUDGET_POLICY"), "error": str(exc)[:300], "provider": source["id"]})
                continue
            emitted = False
            finalized = False
            iterator = None
            try:
                permitted_id = self.exchange._authorize(reservation, request_id)
                iterator = self.exchange.stream(source["id"], definition["id"], prompt, system, max_output_tokens, permitted_id)
                async for event in iterator:
                    if event["type"] == "delta":
                        emitted = True
                        yield event
                    elif event["type"] == "completed":
                        result = event["result"]
                        ledger_row = self._settle(result, source, definition, reservation, estimate)
                        finalized = True
                        result.update(ledger=ledger_row, policy=policy, errors=errors + result.get("errors", []), estimated_cost=estimate)
                        yield event
                        return
                    else:
                        errors.extend(event["result"].get("errors", []))
            finally:
                if iterator is not None:
                    await iterator.aclose()
                if not finalized:
                    self.ledger.release(reservation["id"], confirmed_no_charge=source["kind"] == "LOCAL", reason="stream_failed_or_cancelled")
            if emitted or source["kind"] == "CLOUD":
                break  # Never concatenate separate answers or multiply unknown paid charges.
        yield {"type": "failed", "result": {"available": False, "model": None, "provider": None, "text": "", "errors": errors or [{"kind": "UNCONFIGURED", "error": "No streaming model satisfies policy"}]}}

    async def health(self) -> dict:
        return await self.exchange.health()

    async def embed(self, text: str) -> dict:
        identity = "lmstudio" if getattr(self.settings, "model_backend", "ollama") == "openai-local" else "ollama"
        return await self.exchange.adapter(identity).embed(text, self.settings.embedding_model)

    async def cancel(self, request_id: str) -> dict:
        return await self.exchange.cancel(request_id)
