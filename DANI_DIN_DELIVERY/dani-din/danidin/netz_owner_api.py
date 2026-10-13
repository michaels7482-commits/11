# coding: utf-8
"""NETZ owner-gated interactive synthetic fixture route on the EXISTING V101 API.
This module does not create a worker, scheduler, queue, external browser session,
public network listener or second database. No real website or account access.
"""
from __future__ import annotations

import asyncio
import datetime
import hashlib
import hmac
import json
import os
import platform
import re
from pathlib import Path
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .netz_interactive import interact_fixture, validate_actions
from .policy import PolicyError, safe_path
from .storage import canonical_json, now, uid

_APPROVAL_ID = re.compile(r"^[a-f0-9]{32}$")
_SINGLE_BROWSER = asyncio.Semaphore(1)


class NetzFixtureRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    html: str = Field(min_length=1, max_length=120_000)
    actions: list[dict] = Field(default_factory=list, max_length=15)
    synthetic_owner_fixture: Literal[True]
    screenshot: bool = True


def _check_owner_scope():
    """Fresh per-request OWNER gate. Desktop exception expires today at 11."""
    host = platform.node()
    if host == "MICHAEL-LAPTOP":
        gate = Path.home() / "StudioShmidt" / "control" / "continuity" / "owner_gate.json"
        if not gate.is_file():
            raise PolicyError("Owner gate is missing")
        state = json.loads(gate.read_text(encoding="utf-8"))
        if state.get("laptop") != "ALLOW_HEAVY":
            raise PolicyError("Owner stopped or limited heavy laptop work")
    elif host == "מיכאל-חיים":
        current = datetime.datetime.now().astimezone()
        if current.date().isoformat() != "2026-10-13" or current.hour >= 11:
            raise PolicyError("Desktop owner work window expired")
    else:
        raise PolicyError("Unrecognized machine; owner authorization absent")


def _verified_payload(engine, approval):
    try:
        body = json.loads(approval["preview_json"])
        signature = body.pop("signature")
        expected = hmac.new(engine.policy.key, canonical_json(body).encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise PolicyError("NETZ preview signature changed")
        if body.get("kind") != "owner_synthetic_fixture":
            raise PolicyError("NETZ only accepts owner synthetic fixture")
        html = body["html"]
        actions = validate_actions(body["actions"])
        if hashlib.sha256(html.encode("utf-8")).hexdigest() != body["html_sha256"]:
            raise PolicyError("NETZ HTML fingerprint changed")
        if len(html.encode("utf-8")) > 120_000:
            raise PolicyError("NETZ fixture too large")
        return body, actions
    except (KeyError, ValueError, TypeError) as exc:
        raise PolicyError("Invalid NETZ approval payload") from exc


def _pinned_chromium():
    """Reuse only the previously verified local Playwright Chromium; never download."""
    executable = Path(os.environ["LOCALAPPDATA"]) / "ms-playwright" / "chromium-1243" / "chrome-win64" / "chrome.exe"
    expected = "9b07943f834485b43c9d54caea2951c78715f9f07070a80ab6658465ebd3e711"
    if not executable.is_file() or hashlib.sha256(executable.read_bytes()).hexdigest() != expected:
        raise PolicyError("Pinned local Chromium is missing or changed")
    return str(executable)


def register_netz_fixture_routes(app, engine, owner_dependencies):
    store = engine.store

    @app.post("/api/netz/fixture/preview", dependencies=owner_dependencies)
    async def netz_fixture_preview(body: NetzFixtureRequest):
        _check_owner_scope()
        actions = validate_actions(body.actions)
        html = body.html
        if len(html.encode("utf-8")) > 120_000:
            raise PolicyError("Fixture exceeds 120KB")
        count = store.one("SELECT count(*) AS n FROM approvals WHERE action_type='netz.fixture' AND status IN ('PENDING','APPROVED','EXECUTING')")
        if count and count["n"] >= 4:
            raise HTTPException(429, "Too many pending NETZ owner approvals")
        payload = {
            "kind": "owner_synthetic_fixture",
            "html": html,
            "html_sha256": hashlib.sha256(html.encode("utf-8")).hexdigest(),
            "actions": actions,
            "screenshot": bool(body.screenshot),
            "scope": "local_synthetic_only",
            "public_network": False,
            "owner_confirmed": True,
        }
        payload["signature"] = hmac.new(engine.policy.key, canonical_json(payload).encode("utf-8"), hashlib.sha256).hexdigest()
        identity = uid()
        expires = now() + 300
        store.execute("INSERT INTO approvals VALUES (?,?,?,?,?,?,?)",
                      (identity, "netz.fixture", canonical_json(payload), "PENDING", now(), None, expires))
        store.event("NETZ_FIXTURE_PREVIEWED", {"approval_id": identity, "html_sha256": payload["html_sha256"],
                                              "actions_count": len(actions), "expires_at": expires}, identity)
        return {"approval_id": identity, "status": "PENDING", "html_sha256": payload["html_sha256"],
                "actions_count": len(actions), "expires_at": expires, "mode": "local_synthetic_only",
                "next": "Use the existing owner /api/approvals/{id}/decide endpoint"}

    @app.post("/api/netz/fixture/{approval_id}/execute", dependencies=owner_dependencies)
    async def netz_fixture_execute(approval_id: str):
        _check_owner_scope()
        if not _APPROVAL_ID.fullmatch(approval_id):
            raise HTTPException(422, "Invalid NETZ approval ID")
        row = store.one("SELECT * FROM approvals WHERE id=? AND action_type='netz.fixture'", (approval_id,))
        if not row or row["status"] != "APPROVED" or row["expires_at"] <= now():
            raise PolicyError("NETZ owner approval missing, expired or consumed")
        body, actions = _verified_payload(engine, row)
        # One-time atomic claim. A crash during Chromium execution is terminal:
        # never retry a possibly completed external side effect.
        changed = store.execute("UPDATE approvals SET status='EXECUTING' WHERE id=? AND status='APPROVED' AND expires_at>?",
                                (approval_id, now()))
        if changed != 1:
            raise PolicyError("NETZ approval already consumed")
        try:
            async with _SINGLE_BROWSER:
                _check_owner_scope()
                result = await asyncio.wait_for(
                    interact_fixture(body["html"], actions, executable_path=_pinned_chromium(),
                                     owner_approved_fixture=True, screenshot=body["screenshot"]),
                    timeout=35)
                _check_owner_scope()
            if result.get("status") != "VERIFIED_FIXTURE_ONLY" or not result.get("synthetic_fixture"):
                raise PolicyError("NETZ did not return synthetic fixture evidence")
            evidence = store.put_evidence(
                canonical_json({"approval_id": approval_id, "html_sha256": body["html_sha256"],
                                "result": result}).encode("utf-8"),
                "NETZ_OWNER_FIXTURE", approval_id,
                metadata={"mode": "local_synthetic_only", "public_network": False}, suffix=".json")
            store.execute("UPDATE approvals SET status='EXECUTED' WHERE id=? AND status='EXECUTING'", (approval_id,))
            store.event("NETZ_FIXTURE_EXECUTED",
                        {"approval_id": approval_id, "evidence_id": evidence["id"],
                         "evidence_sha256": evidence["sha256"], "dom_sha256": result["dom_sha256"]},
                        approval_id)
            return {"status": "VERIFIED_FIXTURE_ONLY", "approval_id": approval_id,
                    "evidence_id": evidence["id"], "evidence_sha256": evidence["sha256"],
                    "dom_sha256": result["dom_sha256"], "screenshot_sha256": result["screenshot_sha256"],
                    "actions": result["actions"], "browser_network_allowed": False,
                    "real_website_navigation": False}
        except BaseException as exc:
            store.execute("UPDATE approvals SET status='FAILED' WHERE id=? AND status='EXECUTING'", (approval_id,))
            store.event("NETZ_FIXTURE_FAILED", {"approval_id": approval_id,
                                                "error_type": type(exc).__name__}, approval_id)
            if isinstance(exc, asyncio.CancelledError):
                raise
            raise HTTPException(503, "NETZ isolated fixture execution failed; inspect local audit") from None

    @app.get("/api/netz/fixture/{approval_id}/receipt", dependencies=owner_dependencies)
    async def netz_fixture_receipt(approval_id: str):
        _check_owner_scope()
        if not _APPROVAL_ID.fullmatch(approval_id):
            raise HTTPException(422, "Invalid NETZ approval ID")
        row = store.one("SELECT status FROM approvals WHERE id=? AND action_type='netz.fixture'", (approval_id,))
        if not row:
            raise HTTPException(404, "NETZ approval not found")
        if row["status"] != "EXECUTED":
            return {"status": row["status"], "verified": False}
        event = store.one("SELECT * FROM events WHERE trace_id=? AND type='NETZ_FIXTURE_EXECUTED' ORDER BY id DESC LIMIT 1",
                          (approval_id,))
        if not event:
            return {"status": "UNVERIFIED", "verified": False}
        payload = json.loads(event["payload_json"])
        evidence = store.one("SELECT * FROM evidence WHERE id=?", (payload["evidence_id"],))
        if not evidence:
            return {"status": "UNVERIFIED", "verified": False}
        try:
            file = safe_path(engine.settings.evidence_dir, evidence["path"])
            valid = file.is_file() and hashlib.sha256(file.read_bytes()).hexdigest() == evidence["sha256"]
        except (OSError, ValueError):
            valid = False
        return {"status": "EXECUTED" if valid else "UNVERIFIED",
                "verified": valid, "approval_id": approval_id,
                "evidence_id": evidence["id"], "evidence_sha256": evidence["sha256"],
                "dom_sha256": payload["dom_sha256"],
                "scope": "local_synthetic_only"}

