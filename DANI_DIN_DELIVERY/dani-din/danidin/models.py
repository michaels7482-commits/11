"""Bounded, replaceable local inference. No generated offline placeholders."""
from __future__ import annotations

import asyncio
import ipaddress
import json
import math
import re
from typing import Any, Protocol
from urllib.parse import urlsplit, urlunsplit

import httpx


class ModelError(ValueError):
    """An invalid local inference configuration or request."""


class ModelBackend(Protocol):
    async def health(self) -> dict[str, Any]: ...
    async def generate(self, prompt: str, role: str = "researcher", system: str = "") -> dict[str, Any]: ...
    async def embed(self, text: str) -> dict[str, Any]: ...


class _EndpointError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


MAX_PROMPT = 65536
MAX_SYSTEM = 8192
MAX_EMBED_TEXT = 16000
MAX_OUTPUT = 32768
MAX_VECTOR_DIMENSIONS = 4096
_MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}\Z")


def valid_vector(value: Any) -> list[float] | None:
    """Reject corrupt, nonfinite, empty, zero or unreasonably large vectors."""
    if not isinstance(value, list) or not 1 <= len(value) <= MAX_VECTOR_DIMENSIONS:
        return None
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in value):
        return None
    try:
        vector = [float(x) for x in value]
        if not all(math.isfinite(x) for x in vector) or math.hypot(*vector) == 0:
            return None
        # Prevent overflow in subsequent dot products.
        norm = math.hypot(*vector)
        if not math.isfinite(norm):
            return None
        return [x / norm for x in vector]
    except (ValueError, OverflowError):
        return None


def _bounded_text(value: Any, name: str, bound: int, *, empty: bool = False) -> str:
    if not isinstance(value, str) or (not empty and not value.strip()):
        raise ModelError(f"{name} must be a nonempty string")
    if len(value) > bound:
        raise ModelError(f"{name} exceeds {bound} characters")
    return value


def _local_url(value: str) -> str:
    try:
        parsed = urlsplit(value)
        port = parsed.port
        host = parsed.hostname
        if parsed.scheme not in {"http", "https"} or not host:
            raise ValueError("Use an HTTP(S) loopback Ollama address")
        if parsed.username is not None or parsed.password is not None or parsed.query or parsed.fragment:
            raise ValueError("Credentials, query and fragment are forbidden in Ollama URL")
        if parsed.path not in {"", "/"}:
            raise ValueError("Ollama URL must not include a path")
        if host.lower() == "localhost":
            # Avoid trusting DNS/proxy settings for even this local hostname.
            host = "127.0.0.1"
        elif not ipaddress.ip_address(host).is_loopback:
            raise ValueError("Ollama must run on a loopback address")
        authority = f"[{host}]" if ":" in host else host
        if port is not None:
            authority += f":{port}"
        return urlunsplit((parsed.scheme, authority, "", "", ""))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ModelError(f"Invalid Ollama URL: {exc}") from exc


class ModelRouter:
    """Try distinct configured Ollama models with bounded, nonstreaming inference.

    Transport injection supports deterministic HTTP tests. Normal operation always
    contacts the configured local Ollama instance; it never fabricates responses.
    """

    def __init__(self, settings: Any, *, transport: httpx.AsyncBaseTransport | None = None):
        self.settings = settings
        self.url = _local_url(settings.ollama_url)
        configured = tuple(dict.fromkeys(settings.models))
        if len(configured) > 8 or any(not isinstance(x, str) or not _MODEL_NAME.fullmatch(x) for x in configured):
            raise ModelError("Configure at most eight valid Ollama model names")
        self.models = configured
        self.embedding_model = settings.embedding_model
        if self.embedding_model and not _MODEL_NAME.fullmatch(self.embedding_model):
            raise ModelError("Invalid embedding model name")
        self.timeout = float(settings.model_timeout)
        if not math.isfinite(self.timeout) or not 0 < self.timeout <= 300:
            raise ModelError("model_timeout must be between 0 and 300 seconds")
        self.max_bytes = min(int(settings.max_bytes), 2_000_000)
        if self.max_bytes < 128:
            raise ModelError("max_bytes must be at least 128")
        self.transport = transport

    async def _request(self, method: str, endpoint: str, payload: dict | None = None) -> dict:
        async with asyncio.timeout(self.timeout):
            return await self._request_bounded(method, endpoint, payload)

    async def _request_bounded(self, method: str, endpoint: str, payload: dict | None = None) -> dict:
        timeout = httpx.Timeout(self.timeout, connect=min(5.0, self.timeout))
        async with httpx.AsyncClient(timeout=timeout, trust_env=False, follow_redirects=False,
                                     transport=self.transport) as client:
            async with client.stream(method, self.url + endpoint, json=payload) as response:
                if response.status_code != 200:
                    raise _EndpointError(f"Ollama returned HTTP {response.status_code}", response.status_code)
                length = response.headers.get("content-length")
                if length and length.isdecimal() and int(length) > self.max_bytes:
                    raise _EndpointError("Ollama response exceeds configured byte limit")
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    if len(body) + len(chunk) > self.max_bytes:
                        raise _EndpointError("Ollama response exceeds configured byte limit")
                    body.extend(chunk)
                try:
                    result = json.loads(body)
                except (ValueError, UnicodeDecodeError) as exc:
                    raise _EndpointError("Ollama returned invalid JSON") from exc
                if not isinstance(result, dict):
                    raise _EndpointError("Ollama response must be a JSON object")
                if result.get("error"):
                    raise _EndpointError(str(result["error"])[:300])
                return result

    @staticmethod
    def _error(exc: Exception, model: str | None = None) -> dict:
        if isinstance(exc, (httpx.TimeoutException, TimeoutError)):
            kind = "TIMEOUT"
        elif isinstance(exc, httpx.HTTPError):
            kind = "CONNECTION"
        else:
            kind = "INVALID_RESPONSE"
        return {"model": model, "kind": kind, "error": str(exc)[:300]}

    async def health(self) -> dict:
        try:
            data = await self._request("GET", "/api/tags")
            installed = []
            for item in data.get("models", []):
                if isinstance(item, dict) and isinstance(item.get("name"), str):
                    installed.append(item["name"])
            # Ollama exposes implicit :latest tags in /api/tags.
            present = set(installed) | {x.removesuffix(":latest") for x in installed}
            missing = [x for x in self.models if x not in present]
            return {"available": any(x in present for x in self.models), "server_available": True,
                    "models": installed, "configured_models": list(self.models),
                    "missing_models": missing, "embedding_model": self.embedding_model,
                    "embedding_available": self.embedding_model in present, "errors": []}
        except (httpx.HTTPError, _EndpointError, OSError, ValueError, TypeError, TimeoutError) as exc:
            return {"available": False, "server_available": False, "models": [],
                    "configured_models": list(self.models), "missing_models": list(self.models),
                    "embedding_model": self.embedding_model, "embedding_available": False,
                    "errors": [self._error(exc)]}

    async def generate(self, prompt: str, role: str = "researcher", system: str = "") -> dict:
        _bounded_text(prompt, "prompt", MAX_PROMPT)
        _bounded_text(system, "system", MAX_SYSTEM, empty=True)
        errors = []
        offset = {"critic": 1, "verifier": 2}.get(role, 0)
        if self.models:
            offset %= len(self.models)
        ordered = self.models[offset:] + self.models[:offset]
        for model in ordered:
            try:
                data = await self._request("POST", "/api/generate", {
                    "model": model, "prompt": prompt, "system": system, "stream": False,
                    "keep_alive": "0s", "options": {"temperature": 0.2, "num_predict": 1024, "num_ctx": 8192},
                    **({"format": "json"} if role == "assistant" else {}),
                })
                result = data.get("response")
                if not isinstance(result, str) or not result.strip() or len(result) > MAX_OUTPUT:
                    raise _EndpointError("Ollama returned empty, oversized or invalid generated text")
                if data.get("done") is False:
                    raise _EndpointError("Ollama returned an incomplete generation")
                actual_model = data.get("model", model)
                if not isinstance(actual_model, str) or not _MODEL_NAME.fullmatch(actual_model):
                    raise _EndpointError("Ollama returned an invalid model identity")
                return {"available": True, "model": actual_model, "requested_model": model, "text": result, "errors": errors,
                        "runtime": "ollama", "role": role}
            except (httpx.HTTPError, _EndpointError, OSError, ValueError, TimeoutError) as exc:
                errors.append(self._error(exc, model))
        if not ordered:
            errors.append({"model": None, "kind": "UNCONFIGURED", "error": "No local generation models configured"})
        return {"available": False, "model": None, "text": "", "errors": errors,
                "runtime": "ollama", "role": role}

    async def embed(self, text: str) -> dict:
        _bounded_text(text, "embedding input", MAX_EMBED_TEXT)
        if not self.embedding_model:
            return {"available": False, "model": None, "vector": [],
                    "errors": [{"kind": "UNCONFIGURED", "error": "No embedding model configured", "model": None}]}
        try:
            try:
                data = await self._request("POST", "/api/embed", {
                    "model": self.embedding_model, "input": text, "truncate": False, "keep_alive": "0s",
                })
                embeddings = data.get("embeddings")
                raw = embeddings[0] if isinstance(embeddings, list) and len(embeddings) == 1 else None
            except _EndpointError as exc:
                if exc.status != 404:
                    raise
                # Compatibility with older local Ollama versions; still real inference.
                data = await self._request("POST", "/api/embeddings", {
                    "model": self.embedding_model, "prompt": text, "keep_alive": "0s",
                })
                raw = data.get("embedding")
            vector = valid_vector(raw)
            if vector is None:
                raise _EndpointError("Ollama returned an invalid embedding vector")
            actual_model = data.get("model", self.embedding_model)
            if not isinstance(actual_model, str) or not _MODEL_NAME.fullmatch(actual_model):
                raise _EndpointError("Ollama returned an invalid embedding model identity")
            return {"available": True, "model": actual_model, "vector": vector, "errors": []}
        except (httpx.HTTPError, _EndpointError, OSError, ValueError, TimeoutError) as exc:
            return {"available": False, "model": self.embedding_model, "vector": [],
                    "errors": [self._error(exc, self.embedding_model)]}
