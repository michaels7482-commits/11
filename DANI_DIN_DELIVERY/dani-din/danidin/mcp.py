"""Dependency-free MCP stdio transport. The tool server cannot approve actions."""
from __future__ import annotations

import asyncio
import json
import sys

from . import __version__


def tool(name,description,properties=None,required=()):
    return dict(name=name,description=description,inputSchema=dict(type="object",properties=properties or {},
                required=list(required),additionalProperties=False))


S={"type":"string"}
TOOLS=[
 tool("health","Local engine health. No cloud or credit account required."),
 tool("manager_status","Read Dani-Din's canonical manager and execution status."),
 tool("list_departments","Read configured department responsibilities; does not grant tool authority."),
 tool("automation_status","Read installed durable automation loops; does not install or start them."),
 tool("dispatch_work","Queue idempotent department work over existing authorized sources; execution remains governed by local policy.",
      {"title":S,"outcome":S,"source_ids":{"type":"array","items":S,"minItems":1,"maxItems":10},
       "department_id":S,"project_id":S,"idempotency_key":S},
      ["title","outcome","source_ids","department_id","idempotency_key"]),
 tool("list_files","List files only inside the configured local workspace.",{"path":S}),
 tool("read_file","Read a bounded UTF-8 workspace file.",{"path":S},["path"]),
 tool("search_files","Bounded literal text search inside local workspace.",{"query":S,"path":S},["query"]),
 tool("preview_write","Create exact file write preview. Human must approve in dashboard.",{"path":S,"content":S,"expected_sha256":S},["path","content"]),
 tool("preview_command","Create argv command preview; never runs before human approval. No OS sandbox is promised.",
      {"argv":{"type":"array","items":S,"minItems":1,"maxItems":30},"cwd":S},["argv"]),
 tool("execute_approved","Consume a human-approved exact file, command or report action. Cannot approve.",{"approval_id":S},["approval_id"]),
 tool("approval_status","Read a pending/approved action preview; no authority to approve.",{"approval_id":S},["approval_id"]),
 tool("preview_source","Propose an exact source. The owner must approve access and terms in the dashboard.",
      {"url":S,"license":S},["url"]),
 tool("create_mission","Queue a local three-scout mission over authorized sources.",
      {"title":S,"outcome":S,"source_ids":{"type":"array","items":S,"minItems":1,"maxItems":10}},["title","outcome","source_ids"]),
 tool("list_missions","List recent local missions."),
 tool("search_memory","Retrieve real local BM25/vector/graph evidence.",{"query":S},["query"]),
 tool("add_memory","Store explicitly supplied local memory with provenance.",{"content":S,"provenance":S,"kind":S},["content"]),
 tool("ask","Ask installed local models with memory context. Proposed actions remain pending.",{"question":S},["question"]),
 tool("council","Run sequential local model council; explicitly report reused/unavailable models.",{"question":S},["question"]),
 tool("browser_preview","Capture a script-disabled static authorized source using real Playwright if installed.",{"source_id":S},["source_id"]),
]
TOOL_BY_NAME={t["name"]:t for t in TOOLS}


def _validate(name,arguments):
    if name not in TOOL_BY_NAME or not isinstance(arguments,dict): raise ValueError("Unknown tool or invalid arguments")
    schema=TOOL_BY_NAME[name]["inputSchema"]
    if set(arguments)-set(schema["properties"]) or set(schema["required"])-set(arguments):
        raise ValueError("Missing or unknown tool arguments")
    for key,value in arguments.items():
        shape=schema["properties"][key]; kind=shape["type"]
        if kind=="string" and (not isinstance(value,str) or len(value)>500_000): raise ValueError("Invalid string argument")
        if kind=="boolean" and type(value) is not bool: raise ValueError("Invalid boolean argument")
        if kind=="array" and (not isinstance(value,list) or not shape.get("minItems",0)<=len(value)<=shape.get("maxItems",100) or any(not isinstance(x,str) or len(x)>10000 for x in value)):
            raise ValueError("Invalid array argument")


async def call_tool(engine,name,args):
    _validate(name,args)
    c=engine.commander
    if name=="health": return engine.status()
    if name=="manager_status": return await asyncio.to_thread(engine.marathon.status)
    if name=="list_departments": return await asyncio.to_thread(engine.enterprise.departments)
    if name=="automation_status": return await asyncio.to_thread(engine.marathon.loop_status)
    if name=="dispatch_work":
        return await asyncio.to_thread(engine.enterprise.dispatch,args["title"],args["outcome"],args["source_ids"],
                                       args["department_id"],args.get("project_id"),idempotency_key=args["idempotency_key"])
    if name=="list_files": return await asyncio.to_thread(engine.owner_native,'list_files',args.get("path",""))
    if name=="read_file": return await asyncio.to_thread(engine.owner_native,'read_file',args["path"])
    if name=="search_files": return await asyncio.to_thread(engine.owner_native,'search',args["query"],args.get("path",""))
    if name=="preview_write": return await asyncio.to_thread(engine.owner_native,'preview_write',args["path"],args["content"],args.get("expected_sha256"))
    if name=="preview_command": return await asyncio.to_thread(engine.owner_native,'preview_command',args["argv"],args.get("cwd","."))
    if name=="approval_status":
        row=engine.store.one("SELECT * FROM approvals WHERE id=?",(args["approval_id"],))
        if not row: raise ValueError("Unknown approval")
        return row
    if name=="execute_approved":
        row=engine.store.one("SELECT * FROM approvals WHERE id=?",(args["approval_id"],))
        if not row: raise ValueError("Unknown approval")
        if row["action_type"] in {"file.write","command.run"}: return await asyncio.to_thread(engine.owner_native,'execute',args["approval_id"])
        if row["action_type"]=="report.export": return await asyncio.to_thread(engine.execute_export,args["approval_id"])
        if row["action_type"]=="source.authorize": return await asyncio.to_thread(engine.execute_source,args["approval_id"])
        if row["action_type"] in {"browser.click","browser.fill"}: return await engine.owner_browser_execute(args["approval_id"])
        raise ValueError("Action execution is unavailable for this type")
    if name=="preview_source": return engine.preview_source(args["url"],args.get("license","unknown"))
    if name=="create_mission": return engine.create_mission(args["title"],args["outcome"],args["source_ids"])
    if name=="list_missions": return engine.store.all("SELECT * FROM missions ORDER BY created_at DESC LIMIT 100")
    if name=="search_memory": return await engine.memory.search(args["query"])
    if name=="add_memory": return await engine.memory.add(args["content"],kind=args.get("kind","OBSERVED"),provenance=args.get("provenance","MCP client supplied"))
    if name=="ask": return await engine.ask(args["question"])
    if name=="council": return await engine.council_v101.run(args["question"])
    if name=="browser_preview": return await engine.owner_browser_preview(args["source_id"])
    raise ValueError("Unknown tool")


class MCPServer:
    PROTOCOL_VERSIONS = {"2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"}

    def __init__(self,engine):
        self.engine,self.initialized=engine,False
        self._initialize_received=False

    async def handle(self,message):
        if not isinstance(message,dict) or message.get("jsonrpc")!="2.0":
            return dict(jsonrpc="2.0",id=None,error=dict(code=-32600,message="Invalid request"))
        identity=message.get("id")
        method=message.get("method")
        params=message.get("params",{})
        if not isinstance(params,dict): return dict(jsonrpc="2.0",id=identity,error=dict(code=-32602,message="Invalid params"))
        if "id" not in message:
            if method=="notifications/initialized" and self._initialize_received:
                self.initialized=True
            return None
        try:
            if method=="initialize":
                if self._initialize_received:
                    raise ValueError("The MCP session has already been initialized")
                requested=params.get("protocolVersion")
                version=requested if requested in self.PROTOCOL_VERSIONS else "2025-11-25"
                self._initialize_received=True
                result=dict(protocolVersion=version,capabilities=dict(tools=dict(listChanged=False)),
                    serverInfo=dict(name="dani-din-local",version=__version__),
                    instructions="All data stays local. Approval is only through the owner's authenticated dashboard; no approval tool exists.")
            elif method=="ping": result={}
            elif not self.initialized: raise ValueError("Complete initialize and notifications/initialized first")
            elif method=="tools/list": result=dict(tools=TOOLS)
            elif method=="tools/call":
                try:
                    value=await call_tool(self.engine,params.get("name"),params.get("arguments",{}))
                    result=dict(content=[dict(type="text",text=json.dumps(value,ensure_ascii=False,default=str))],isError=False)
                except (ValueError,RuntimeError,OSError,KeyError) as exc:
                    result=dict(content=[dict(type="text",text=f"{type(exc).__name__}: {str(exc)[:500]}")],isError=True)
            else: return dict(jsonrpc="2.0",id=identity,error=dict(code=-32601,message="Method not found"))
            return dict(jsonrpc="2.0",id=identity,result=result)
        except ValueError as exc: return dict(jsonrpc="2.0",id=identity,error=dict(code=-32602,message=str(exc)))


async def serve_stdio(engine):
    server=MCPServer(engine)
    while True:
        line=await asyncio.to_thread(sys.stdin.buffer.readline,2_100_001)
        if not line: break
        if len(line)>2_100_000 or not line.endswith(b"\n"):
            response=dict(jsonrpc="2.0",id=None,error=dict(code=-32600,message="Message exceeds limit"))
            # Discard an overlong frame; do not interpret its remaining bytes as another message.
            if not line.endswith(b"\n"):
                while True:
                    remaining=await asyncio.to_thread(sys.stdin.buffer.readline,2_100_001)
                    if not remaining or remaining.endswith(b"\n"): break
        else:
            try: response=await server.handle(json.loads(line))
            except (ValueError,UnicodeDecodeError): response=dict(jsonrpc="2.0",id=None,error=dict(code=-32700,message="Parse error"))
            except Exception:
                response=dict(jsonrpc="2.0",id=None,error=dict(code=-32603,message="Internal tool error; consult local diagnostics"))
        if response is not None:
            sys.stdout.write(json.dumps(response,ensure_ascii=False,default=str)+"\n"); sys.stdout.flush()
