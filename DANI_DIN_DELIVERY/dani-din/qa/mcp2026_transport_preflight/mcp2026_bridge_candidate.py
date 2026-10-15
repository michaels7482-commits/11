"""MCP 2026-07-28 stateless READ-ONLY QA candidate for V101.

This is only a pure routing adapter. It starts no server, changes no live
database, has no write/dispatch tools and never supplies its own authority.
The existing trusted loopback HTTP layer MUST enforce bearer, host, origin,
TLS/proxy policy, duplicate-header rejection and body limits first.
"""
from __future__ import annotations
import json
import re
from typing import Callable

VERSION = "2026-07-28"
READ_ONLY = frozenset({"health", "manager_status", "list_departments",
                      "automation_status", "list_missions", "search_memory"})
KEY_VERSION = "io.modelcontextprotocol/protocolVersion"
KEY_CAPS = "io.modelcontextprotocol/clientCapabilities"
KEY_INFO = "io.modelcontextprotocol/clientInfo"
KEY_SERVER = "io.modelcontextprotocol/serverInfo"
MAX_INPUT = 65536
MAX_RESULT = 65536
SAFE_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,99}$")
TOOL_CATALOG_TTL = 30000

def respond(ident, result):
    return {"jsonrpc": "2.0", "id": ident,
            "result": {"resultType": "complete", **result,
                       "_meta": {KEY_SERVER: {"name": "dani-din-local-readonly",
                                             "version": "QA_ONLY"}}}}

def reject(ident, code, message):
    return {"jsonrpc": "2.0", "id": ident,
            "error": {"code": code, "message": message}}

def route(headers: dict, payload: dict, *, authorized: bool, tools: list,
          read_tool: Callable):
    """One self-contained 2026 request, read-only and fail-closed.

    The authorized bool must come from the trusted existing gateway, not
    the request data, model output or untrusted HTTP header values.
    """
    if type(authorized) is not bool or not authorized:
        raise PermissionError("Native owner authentication required")
    if not isinstance(headers, dict) or not isinstance(payload, dict):
        return reject(None, -32600, "Invalid MCP request")
    if len(repr(payload)) > MAX_INPUT:
        return reject(None, -32600, "MCP request size limit exceeded")
    folded = [str(key).lower() for key in headers]
    if len(folded) != len(set(folded)):
        return reject(payload.get("id"), -32600, "Ambiguous repeated protocol headers")
    h = {str(k).lower(): str(v) for k, v in headers.items()}
    ident = payload.get("id")
    if "mcp-session-id" in h:
        return reject(ident, -32600, "Legacy protocol session unsupported")
    if h.get("mcp-protocol-version") != VERSION:
        return reject(ident, -32600, "MCP version mismatch")
    if h.get("origin") or h.get("sec-fetch-site") not in (None, "same-origin", "none"):
        return reject(ident, -32600, "Foreign origin forbidden")
    if payload.get("jsonrpc") != "2.0" or type(ident) not in (str, int):
        return reject(None, -32600, "JSON-RPC request ID required")
    if isinstance(ident, str) and not 1 <= len(ident) <= 128:
        return reject(None, -32600, "Bounded request ID required")
    params = payload.get("params", {})
    if not isinstance(params, dict):
        return reject(ident, -32602, "Invalid parameters")
    meta = params.get("_meta")
    if not isinstance(meta, dict) or meta.get(KEY_VERSION) != VERSION or not isinstance(meta.get(KEY_CAPS), dict):
        return reject(ident, -32602, "Missing per-request version or capabilities")
    info = meta.get(KEY_INFO)
    # clientInfo is RECOMMENDED, not required by 2026-07-28.
    if info is not None and (not isinstance(info, dict)
        or any(not isinstance(info.get(k), str) or not 1 <= len(info[k]) <= 100
               for k in ("name", "version"))):
        return reject(ident, -32602, "Malformed client identity")
    method = payload.get("method")
    if not isinstance(method, str) or h.get("mcp-method") != method:
        return reject(ident, -32600, "Mcp-Method mismatch")
    if method == "server/discover":
        if set(params) != {"_meta"}:
            return reject(ident, -32602, "Discovery only accepts _meta")
        return respond(ident, {
            "supportedVersions": [VERSION],
            "capabilities": {"tools": {"listChanged": False}},
            "instructions": "Read-only V101 candidate. Owner operations require existing approved interface.",
            "ttlMs": 30000, "cacheScope": "private"
        })
    if method == "tools/list":
        if set(params) != {"_meta"}:
            return reject(ident, -32602, "This bounded catalog does not paginate")
        filtered = [x for x in tools if isinstance(x, dict)
                    and isinstance(x.get("name"), str)
                    and x["name"] in READ_ONLY]
        filtered.sort(key=lambda x: x["name"])
        return respond(ident, {"tools": filtered, "ttlMs": TOOL_CATALOG_TTL,
                               "cacheScope": "private"})
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments", {})
        if (not isinstance(name, str) or SAFE_NAME.fullmatch(name) is None
            or h.get("mcp-name") != name or name not in READ_ONLY
            or not isinstance(args, dict) or set(params) - {"_meta", "name", "arguments"}):
            return reject(ident, -32602, "Unknown or forbidden tool invocation")
        try:
            data = read_tool(name, args)
            raw = json.dumps(data, ensure_ascii=False, separators=(",", ":"),
                             default=str, allow_nan=False)
            if len(raw.encode("utf-8")) > MAX_RESULT:
                return reject(ident, -32603, "Reader result too large")
        except Exception:
            return reject(ident, -32603, "Read-only tool unavailable")
        return respond(ident, {
            "content": [{"type": "text", "text": raw}], "isError": False
        })
    # 2026 removes ping, initialize and client-side session notifications.
    return reject(ident, -32601, "MCP method unavailable")
