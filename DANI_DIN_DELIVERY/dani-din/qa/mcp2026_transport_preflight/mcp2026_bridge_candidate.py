"""MCP 2026-07-28 fail-closed stateless *candidate* for existing gateway integration.
Pure adapter: no new server, worker, queue, transport listener, file or DB writes.
The EXISTING trusted HTTP layer must authenticate bearer token before calling.
Only read-only tools are exposed until separate owner-native write E2E is verified.
"""
from __future__ import annotations
import re
from typing import Callable

VERSION="2026-07-28"
READ_ONLY=frozenset({"health","manager_status","list_departments",
                    "automation_status","list_missions","search_memory"})
CLIENT_INFO_KEY="io.modelcontextprotocol/clientInfo"
MAX_JSON_CHARS=65536
SAFE_NAME=re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,99}$")

def response(identity, value):
    return {"jsonrpc":"2.0","id":identity,"result":value}
def reject(identity, code, message):
    return {"jsonrpc":"2.0","id":identity,"error":{"code":code,"message":message}}

def route(headers:dict, payload:dict, *, authorized:bool, tools:list, read_tool:Callable):
    """Stateless self-contained RPC; caller owns host/origin/Bearer/CSRF checks.

    authorized is a trusted boolean derived from native gateway policy, never
    supplied by the model, LLM text or HTTP body. The backend call is only an
    allowlisted existing engine reader, *not* native write/dispatch capability.
    """
    if type(authorized) is not bool or not authorized:
        raise PermissionError("Authenticated local caller required")
    if not isinstance(headers,dict) or not isinstance(payload,dict):
        return reject(None,-32600,"Invalid MCP request")
    h={str(k).lower():str(v) for k,v in headers.items()}
    if "mcp-session-id" in h or h.get("mcp-protocol-version")!=VERSION:
        return reject(payload.get("id"),-32600,"Legacy session or version mismatch")
    if h.get("origin") or h.get("sec-fetch-site") not in (None,"same-origin","none"):
        return reject(payload.get("id"),-32600,"Foreign origin forbidden")
    if payload.get("jsonrpc")!="2.0" or "id" not in payload or not isinstance(payload.get("id"),(str,int)):
        return reject(None,-32600,"JSON-RPC request ID required")
    params=payload.get("params",{})
    if not isinstance(params,dict):
        return reject(payload["id"],-32602,"Invalid parameters")
    meta=params.get("_meta")
    info=meta.get(CLIENT_INFO_KEY) if isinstance(meta,dict) else None
    if not isinstance(info,dict) or not all(isinstance(info.get(v),str) and 0<len(info[v])<=100 for v in ("name","version")):
        return reject(payload["id"],-32602,"Client identity missing")
    method=payload.get("method")
    if not isinstance(method,str) or h.get("mcp-method")!=method:
        return reject(payload["id"],-32600,"Mcp-Method mismatch")
    if method=="server/discover":
        return response(payload["id"],{
          "protocolVersion":VERSION,
          "serverInfo":{"name":"dani-din-local-readonly-candidate","version":"QA_ONLY"},
          "capabilities":{"tools":{"listChanged":False}},
          "extensionSupport":[]})
    if method=="tools/list":
        catalog=[x for x in tools if isinstance(x,dict) and x.get("name") in READ_ONLY]
        catalog.sort(key=lambda x:x["name"])
        return response(payload["id"],{"tools":catalog,"ttlMs":30000,"cacheScope":"client"})
    if method=="ping":
        return response(payload["id"],{})
    if method=="tools/call":
        name=params.get("name")
        args=params.get("arguments",{})
        if (not isinstance(name,str) or not SAFE_NAME.fullmatch(name) or
            h.get("mcp-name")!=name or name not in READ_ONLY or
            not isinstance(args,dict) or len(repr(args))>MAX_JSON_CHARS):
            return reject(payload["id"],-32602,"Tool unavailable or name mismatch")
        try:
            data=read_tool(name,args)
        except Exception:
            return reject(payload["id"],-32603,"Read-only tool unavailable")
        return response(payload["id"],{"content":[{"type":"text","text":str(data)}],"isError":False})
    return reject(payload["id"],-32601,"Method not available")
