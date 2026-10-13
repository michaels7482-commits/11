"""Loopback-only owner dashboard. Model output never supplies authority here."""
from __future__ import annotations

import asyncio
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from dataclasses import dataclass
import hashlib
import ipaddress
import json
from pathlib import Path
import secrets
import time
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from .config import Settings
from . import __version__
from .engine import Engine
from .policy import PolicyError, safe_path
from .storage import Store


COOKIE_NAME = "danidin_session"
SESSION_SECONDS = 8 * 60 * 60
MAX_BODY_BYTES = 2_100_000
STATIC_DIR = Path(__file__).with_name("static")


class LocalGuard:
    """Reject DNS rebinding, foreign origins, remote peers and oversized bodies."""

    def __init__(self, app, port: int):
        self.app, self.port = app, port

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = defaultdict(list)
        for key, value in scope.get("headers", []):
            headers[key.lower()].append(value.decode("latin-1"))
        hosts = headers.get(b"host", [])
        valid_hosts = {f"127.0.0.1:{self.port}", f"localhost:{self.port}", f"[::1]:{self.port}"}
        if self.port == 80:
            valid_hosts |= {"127.0.0.1", "localhost", "[::1]"}
        if len(hosts) != 1 or hosts[0].lower() not in valid_hosts:
            await JSONResponse({"detail": "Local host required"}, status_code=400)(scope, receive, send)
            return
        client = scope.get("client")
        try:
            loopback = not client or ipaddress.ip_address(client[0]).is_loopback
        except ValueError:
            loopback = False
        if not loopback:
            await JSONResponse({"detail": "Loopback connection required"}, status_code=403)(scope, receive, send)
            return
        origins = headers.get(b"origin", [])
        expected_origin = f"{scope.get('scheme', 'http')}://{hosts[0]}"
        if (origins and (len(origins) != 1 or origins[0].lower() != expected_origin.lower())) or any(
            value not in {"same-origin", "none"} for value in headers.get(b"sec-fetch-site", [])
        ):
            await JSONResponse({"detail": "Same origin required"}, status_code=403)(scope, receive, send)
            return
        lengths = headers.get(b"content-length", [])
        try:
            valid_length = not lengths or (len(lengths) == 1 and 0 <= int(lengths[0]) <= MAX_BODY_BYTES)
        except ValueError:
            valid_length = False
        if not valid_length:
            await JSONResponse({"detail": "Request body too large or invalid"}, status_code=413)(scope, receive, send)
            return
        # Bound chunked uploads as well, before the JSON parser allocates a body.
        chunks, size = [], 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            size += len(chunk)
            if size > MAX_BODY_BYTES:
                await JSONResponse({"detail": "Request body too large"}, status_code=413)(scope, receive, send)
                return
            chunks.append(chunk)
            if not message.get("more_body", False):
                break
        replayed = False

        async def replay():
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": b"".join(chunks), "more_body": False}
            return await receive()

        async def secure_send(message):
            if message["type"] == "http.response.start":
                message.setdefault("headers", []).extend([
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"no-referrer"),
                    (b"cache-control", b"no-store"),
                    (b"content-security-policy", b"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"),
                ])
            await send(message)

        await self.app(scope, replay, secure_send)


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Login(Body):
    token: SecretStr


class BootstrapLogin(Body):
    nonce: SecretStr


class SourceInput(Body):
    url: str = Field(min_length=1, max_length=4096)
    license: str = Field(default="unknown", max_length=2000)
    refresh_interval: float = Field(default=0, ge=0, le=31_536_000, allow_inf_nan=False)
    terms_checked: bool = False


class SourceAuthorization(Body):
    license: str = Field(min_length=1, max_length=2000)
    terms_checked: bool


class MissionInput(Body):
    title: str = Field(min_length=1, max_length=200)
    outcome: str = Field(min_length=1, max_length=10_000)
    source_ids: list[str] = Field(min_length=1, max_length=10)
    priority: int = Field(default=50, ge=0, le=100)


class ScheduleInput(MissionInput):
    interval_seconds: float = Field(ge=60, le=31_536_000, allow_inf_nan=False)


class Decision(Body):
    approved: bool


class ChatInput(Body):
    question: str = Field(min_length=1, max_length=20_000)


class CouncilQuestion(Body):
    question: str = Field(min_length=1, max_length=4000)
    context: str = Field(default="", max_length=20_000)


class MemoryQuestion(Body):
    question: str = Field(min_length=1, max_length=2048)


class MemoryInput(Body):
    content: str = Field(min_length=1, max_length=32_000)
    kind: str = Field(default="STATED", pattern=r"^(STATED|OBSERVED|HYPOTHESIS|INFERRED)$")
    provenance: str = Field(default="user", min_length=1, max_length=512)
    confidence: float = Field(default=1, ge=0, le=1, allow_inf_nan=False)
    expires_at: float | None = Field(default=None, ge=0, allow_inf_nan=False)


class RelationInput(Body):
    subject: str = Field(min_length=1, max_length=512)
    predicate: str = Field(min_length=1, max_length=128)
    object: str = Field(min_length=1, max_length=512)
    provenance: str = Field(default="user", min_length=1, max_length=512)


class BrowserInput(Body):
    source_id: str = Field(min_length=1, max_length=128)
    action: dict | None = None


class SnapshotInput(Body):
    name: str = Field(min_length=1, max_length=200)


class InventionInput(Body):
    title: str = Field(min_length=1, max_length=300)
    problem: str = Field(min_length=1, max_length=40_000)
    mechanism: str = Field(min_length=1, max_length=40_000)
    novelty_hypothesis: str = Field(default="", max_length=40_000)


class FileWriteInput(Body):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    path: str = Field(min_length=1, max_length=1000)
    content: str = Field(max_length=500_000)
    expected_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")


class CommandInput(Body):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    argv: list[str] = Field(min_length=1, max_length=30)
    cwd: str = Field(default=".", max_length=1000)


@dataclass
class Session:
    csrf: str
    expires_at: float


def create_app(settings: Settings | None = None, engine: Engine | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    settings.ensure()
    engine = engine or Engine(Store(settings), settings)
    store = engine.store
    sessions: dict[str, Session] = {}
    attempts: dict[str, deque] = defaultdict(deque)
    lifecycle_lock = asyncio.Lock()

    @asynccontextmanager
    async def lifespan(app):
        engine.start()
        try:
            yield
        finally:
            await engine.stop()

    app = FastAPI(title="Dani Din — Local Owner API", version=__version__, lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)
    app.state.engine, app.state.settings = engine, settings
    app.add_middleware(LocalGuard, port=settings.port)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, exc):
        # Pydantic's standard errors can echo a secret login token or user text.
        return JSONResponse({"detail": "Invalid request fields", "fields": [
            ".".join(str(part) for part in error["loc"]) for error in exc.errors()
        ]}, status_code=422)

    @app.exception_handler(PolicyError)
    async def invalid_policy(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=403)

    @app.exception_handler(ValueError)
    async def invalid_value(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=400)

    @app.exception_handler(KeyError)
    async def missing_record(request, exc):
        return JSONResponse({"detail": "Record not found"}, status_code=404)

    @app.exception_handler(FileNotFoundError)
    async def missing_file(request, exc):
        return JSONResponse({"detail": "Local file not found"}, status_code=404)

    async def authenticate(request: Request) -> Session:
        session_id = request.cookies.get(COOKIE_NAME, "")
        session = sessions.get(session_id)
        if not session or session.expires_at <= time.time():
            sessions.pop(session_id, None)
            raise HTTPException(401, "Owner login required")
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            given = request.headers.get("x-csrf-token", "")
            if not secrets.compare_digest(given.encode(), session.csrf.encode()):
                raise HTTPException(403, "Valid CSRF token required")
        return session

    owner = [Depends(authenticate)]
    from .netz_owner_api import register_netz_fixture_routes
    register_netz_fixture_routes(app, engine, owner)

    def record(table: str, record_id: str):
        # Table names are closed constants at every call site; IDs are parameters.
        row = store.one(f"SELECT * FROM {table} WHERE id = ?", (record_id,))
        if not row:
            raise HTTPException(404, "Record not found")
        return row

    def rows(table: str, limit: int = 100):
        return store.all(f"SELECT * FROM {table} ORDER BY rowid DESC LIMIT ?", (limit,))

    @app.get("/", include_in_schema=False)
    async def dashboard():
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/ready", include_in_schema=False)
    async def readiness():
        return {"application": "dani-din", "release": "V101", "api_version": "v1"}

    @app.post("/api/session")
    async def login(body: Login, request: Request, response: Response):
        peer = request.client.host if request.client else "local"
        current = time.time()
        history = attempts[peer]
        while history and history[0] < current - 60:
            history.popleft()
        if len(history) >= 8:
            raise HTTPException(429, "Too many login attempts; retry in a minute")
        history.append(current)
        token = body.token.get_secret_value()
        expected = settings.token_path.read_text(encoding="utf-8").strip()
        if len(token) > 1024 or not secrets.compare_digest(
            hashlib.sha256(token.encode()).digest(), hashlib.sha256(expected.encode()).digest()
        ):
            raise HTTPException(401, "Invalid owner token")
        for key in list(sessions):
            if sessions[key].expires_at <= current:
                del sessions[key]
        previous = request.cookies.get(COOKIE_NAME, "")
        sessions.pop(previous, None)
        if len(sessions) >= 256:
            raise HTTPException(429, "Session limit reached")
        session_id = secrets.token_urlsafe(32)
        session = Session(secrets.token_urlsafe(32), current + SESSION_SECONDS)
        sessions[session_id] = session
        response.set_cookie(COOKIE_NAME, session_id, httponly=True, samesite="strict",
                            secure=request.url.scheme == "https", max_age=SESSION_SECONDS, path="/")
        store.event("owner.login", {})
        return {"authenticated": True, "csrf": session.csrf, "expires_at": session.expires_at}

    @app.get("/api/session", dependencies=owner)
    async def session_info(session=Depends(authenticate)):
        return {"authenticated": True, "csrf": session.csrf, "expires_at": session.expires_at}

    @app.post("/api/bootstrap")
    async def bootstrap_login(body: BootstrapLogin, request: Request, response: Response):
        from .ui_bootstrap import consume
        for key in list(sessions):
            if sessions[key].expires_at <= time.time():
                del sessions[key]
        if len(sessions) >= 256:
            raise HTTPException(429, "Session limit reached")
        if not consume(settings, body.nonce.get_secret_value()):
            raise HTTPException(401, "Launcher handoff expired or already used; reopen the application")
        session_id = secrets.token_urlsafe(32)
        session = Session(secrets.token_urlsafe(32), time.time() + SESSION_SECONDS)
        sessions.pop(request.cookies.get(COOKIE_NAME, ""), None)
        sessions[session_id] = session
        response.set_cookie(COOKIE_NAME, session_id, httponly=True, samesite="strict",
                            secure=request.url.scheme == "https", max_age=SESSION_SECONDS, path="/")
        store.event("owner.launcher.login", {})
        return {"authenticated": True, "csrf": session.csrf, "expires_at": session.expires_at}

    @app.delete("/api/session", dependencies=owner)
    async def logout(request: Request, response: Response):
        sessions.pop(request.cookies.get(COOKIE_NAME, ""), None)
        response.delete_cookie(COOKIE_NAME, path="/", httponly=True, samesite="strict")
        store.event("owner.logout", {})
        return {"authenticated": False}

    @app.get("/api/status", dependencies=owner)
    async def status():
        return engine.status()

    @app.get("/api/models/health", dependencies=owner)
    async def model_health():
        return await engine.router.health()

    @app.post("/api/worker/start", dependencies=owner)
    async def worker_start():
        async with lifecycle_lock:
            engine.start()
            store.event("owner.worker.start", {})
            return engine.status()

    @app.post("/api/worker/stop", dependencies=owner)
    async def worker_stop():
        async with lifecycle_lock:
            await engine.stop()
            store.event("owner.worker.stop", {})
            return engine.status()

    @app.get("/api/sources", dependencies=owner)
    async def sources():
        return {"items": rows("sources")}

    @app.post("/api/sources", dependencies=owner)
    async def source_create(body: SourceInput):
        return engine.create_source(**body.model_dump())

    @app.post("/api/sources/{source_id}/authorize", dependencies=owner)
    async def source_authorize(source_id: str, body: SourceAuthorization):
        source = record("sources", source_id)
        if not body.terms_checked:
            raise HTTPException(400, "Source terms must be reviewed by the owner")
        store.execute("UPDATE sources SET allowed=1, license=?, terms_checked_at=? WHERE id=?",
                      (body.license, time.time(), source_id))
        store.event("owner.source.authorized", {"source_id": source_id, "domain": source["domain"]})
        return record("sources", source_id)

    @app.post("/api/sources/{source_id}/revoke", dependencies=owner)
    async def source_revoke(source_id: str):
        record("sources", source_id)
        store.execute("UPDATE sources SET allowed=0 WHERE id=?", (source_id,))
        store.event("owner.source.revoked", {"source_id": source_id})
        return record("sources", source_id)

    @app.get("/api/missions", dependencies=owner)
    async def missions():
        return {"items": rows("missions")}

    @app.post("/api/missions", dependencies=owner)
    async def mission_create(body: MissionInput):
        return engine.create_mission(**body.model_dump())

    @app.get("/api/missions/{mission_id}", dependencies=owner)
    async def mission_detail(mission_id: str):
        return {"mission": record("missions", mission_id),
                "jobs": store.all("SELECT * FROM jobs WHERE mission_id=?", (mission_id,)),
                "findings": store.all("SELECT f.* FROM findings f JOIN mission_findings mf ON mf.finding_id=f.id "
                                      "WHERE mf.mission_id=? ORDER BY f.score DESC", (mission_id,))}

    @app.post("/api/missions/{mission_id}/cancel", dependencies=owner)
    async def mission_cancel(mission_id: str):
        record("missions", mission_id)
        return engine.cancel(mission_id)

    @app.post("/api/missions/{mission_id}/export", dependencies=owner)
    async def mission_export(mission_id: str):
        record("missions", mission_id)
        return engine.export_mission(mission_id)

    @app.get("/api/jobs", dependencies=owner)
    async def jobs():
        return {"items": rows("jobs")}

    @app.get("/api/findings", dependencies=owner)
    async def findings():
        return {"items": rows("findings")}

    @app.get("/api/schedules", dependencies=owner)
    async def schedules():
        return {"items": rows("schedules")}

    @app.post("/api/schedules", dependencies=owner)
    async def schedule_create(body: ScheduleInput):
        values = body.model_dump()
        values.pop("priority")
        return engine.schedule(**values)

    @app.delete("/api/schedules/{schedule_id}", dependencies=owner)
    async def schedule_disable(schedule_id: str):
        record("schedules", schedule_id)
        store.execute("UPDATE schedules SET enabled=0 WHERE id=?", (schedule_id,))
        store.event("owner.schedule.disabled", {"schedule_id": schedule_id})
        return record("schedules", schedule_id)

    @app.get("/api/approvals", dependencies=owner)
    async def approvals():
        return {"items": rows("approvals")}

    @app.post("/api/approvals/{approval_id}/decide", dependencies=owner)
    async def approval_decide(approval_id: str, body: Decision):
        record("approvals", approval_id)
        return engine.decide(approval_id, body.approved)

    @app.post("/api/approvals/{approval_id}/execute", dependencies=owner)
    async def approval_execute(approval_id: str):
        approval = record("approvals", approval_id)
        if approval["action_type"] == "report.export":
            return engine.execute_export(approval_id)
        if approval["action_type"] == "source.authorize":
            return engine.execute_source(approval_id)
        if approval["action_type"] in {"file.write", "command.run"}:
            return await asyncio.to_thread(engine.owner_native,'execute', approval_id)
        if approval["action_type"] == "invention.export":
            raise HTTPException(409, "Invention export is a preview only in this release; no file is exported")
        return await engine.owner_browser_execute(approval_id)

    @app.post("/api/approvals/{approval_id}/undo-write", dependencies=owner)
    async def undo_write(approval_id: str):
        record("approvals", approval_id)
        return await asyncio.to_thread(engine.owner_native,'undo_write', approval_id)

    @app.get("/api/workspace/files", dependencies=owner)
    async def workspace_files(path: str = ""):
        if len(path) > 1000:
            raise HTTPException(422, "Workspace path too long")
        return await asyncio.to_thread(engine.owner_native,'list_files', path)

    @app.get("/api/workspace/read", dependencies=owner)
    async def workspace_read(path: str):
        if not path or len(path) > 1000:
            raise HTTPException(422, "Invalid workspace path")
        return await asyncio.to_thread(engine.owner_native,'read_file', path)

    @app.get("/api/workspace/search", dependencies=owner)
    async def workspace_search(query: str, path: str = ""):
        if not query or len(query) > 1000 or len(path) > 1000:
            raise HTTPException(422, "Invalid workspace search")
        return await asyncio.to_thread(engine.owner_native,'search', query, path)

    @app.post("/api/workspace/write-preview", dependencies=owner)
    async def workspace_write_preview(body: FileWriteInput):
        return await asyncio.to_thread(engine.owner_native,'preview_write', body.path, body.content, body.expected_sha256)

    @app.post("/api/workspace/command-preview", dependencies=owner)
    async def workspace_command_preview(body: CommandInput):
        if any(not arg or len(arg) > 2000 for arg in body.argv):
            raise HTTPException(422, "Invalid command arguments")
        return await asyncio.to_thread(engine.owner_native,'preview_command', body.argv, body.cwd)

    @app.post("/api/browser/preview", dependencies=owner)
    async def browser_preview(body: BrowserInput):
        return await engine.owner_browser_preview(body.source_id, body.action)

    @app.get("/api/memory", dependencies=owner)
    async def memories():
        return {"items": rows("memories"), "relations": rows("relations")}

    @app.post("/api/memory", dependencies=owner)
    async def memory_add(body: MemoryInput):
        return await engine.memory.add(**body.model_dump())

    @app.delete("/api/memory/{memory_id}", dependencies=owner)
    async def memory_delete(memory_id: str):
        record("memories", memory_id)
        result = engine.memory.delete(memory_id)
        return result if isinstance(result, dict) else {"deleted": True, "id": memory_id}

    @app.get("/api/memory/search", dependencies=owner)
    async def memory_search(q: str, limit: int = 8):
        if not q.strip() or len(q) > 2048 or not 1 <= limit <= 50:
            raise HTTPException(422, "Invalid search query or limit")
        return await engine.memory.search(q, limit)

    @app.post("/api/memory/answer", dependencies=owner)
    async def memory_answer(body: MemoryQuestion):
        return await engine.memory.answer(body.question)

    @app.post("/api/memory/index", dependencies=owner)
    async def memory_index():
        return await engine.memory.index_pending(limit=10)

    @app.post("/api/chat", dependencies=owner)
    async def chat(body: ChatInput):
        return await engine.ask(body.question)

    @app.post("/api/memory/relations", dependencies=owner)
    async def memory_relation(body: RelationInput):
        return engine.memory.relate(**body.model_dump())

    @app.get("/api/council", dependencies=owner)
    async def councils():
        return {"items": rows("council_runs")}

    @app.post("/api/council", dependencies=owner)
    async def council_run(body: CouncilQuestion):
        return await engine.council.run(body.question, body.context)

    @app.get("/api/events", dependencies=owner)
    async def events():
        return {"items": rows("events")}

    @app.post("/api/training", dependencies=owner)
    async def training_run():
        return await asyncio.to_thread(engine.training.run)

    @app.get("/api/inventions", dependencies=owner)
    async def inventions():
        return {"items": engine.vault.list()}

    @app.post("/api/inventions", dependencies=owner)
    async def invention_add(body: InventionInput):
        return engine.vault.add(**body.model_dump())

    @app.get("/api/inventions/{invention_id}", dependencies=owner)
    async def invention_detail(invention_id: str):
        return engine.vault.get(invention_id)

    @app.post("/api/inventions/{invention_id}/export-preview", dependencies=owner)
    async def invention_preview(invention_id: str):
        return engine.vault.export_preview(invention_id)

    @app.get("/api/evidence", dependencies=owner)
    async def evidence():
        return {"items": rows("evidence")}

    @app.get("/api/evidence/{evidence_id}/artifact", dependencies=owner)
    async def evidence_artifact(evidence_id: str):
        item = record("evidence", evidence_id)
        base = settings.evidence_dir.resolve()
        candidate = Path(item["path"])
        if not candidate.is_absolute():
            candidate = base / candidate
        try:
            relative = candidate.relative_to(base)
            guarded = safe_path(base, str(relative))
        except (ValueError, PolicyError):
            raise HTTPException(403, "Artifact path rejected")
        if not guarded.is_file():
            raise HTTPException(404, "Artifact unavailable")
        # Force download and prevent active HTML/SVG from running in the dashboard origin.
        return FileResponse(guarded, media_type="application/octet-stream", filename=guarded.name)

    @app.get("/api/exports/{approval_id}/artifact", dependencies=owner)
    async def export_artifact(approval_id: str):
        approval = record("approvals", approval_id)
        if approval["action_type"] != "report.export" or approval["status"] != "EXECUTED":
            raise HTTPException(403, "An executed local report export is required")
        preview = json.loads(approval["preview_json"])
        guarded = safe_path(settings.data_dir / "exports", preview["path"])
        if not guarded.is_file():
            raise HTTPException(404, "Export unavailable")
        return FileResponse(guarded, media_type="application/octet-stream", filename=guarded.name)

    @app.post("/api/integrity/verify", dependencies=owner)
    async def verify_integrity():
        return {"events": store.verify_events(), "evidence": store.verify_evidence()}

    @app.get("/api/snapshots", dependencies=owner)
    async def snapshots():
        return {"items": [{"name": path.name, "modified_at": path.stat().st_mtime}
                          for path in sorted(settings.snapshots_dir.iterdir(), key=lambda p: p.name, reverse=True)
                          if not path.is_symlink() and (path.is_dir() or path.suffix in {".zip", ".sqlite3", ".db"})]}

    @app.post("/api/snapshots", dependencies=owner)
    async def snapshot_create():
        async with lifecycle_lock:
            return engine.snapshots.create()

    @app.post("/api/snapshots/verify", dependencies=owner)
    async def snapshot_verify(body: SnapshotInput):
        return engine.snapshots.verify(body.name)

    @app.post("/api/snapshots/restore", dependencies=owner)
    async def snapshot_restore(body: SnapshotInput):
        async with lifecycle_lock:
            was_running = bool(engine.status().get("running"))
            await engine.stop()
            result = engine.snapshots.restore(body.name)
            if was_running:
                engine.start()
            return {"restore": result, "worker_resumed": was_running}

    from .v101_api import register_v101
    register_v101(app, engine, owner)
    from .company_api import register_company
    register_company(app, engine, owner)
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app
