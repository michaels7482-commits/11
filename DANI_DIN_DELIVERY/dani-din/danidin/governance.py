"""V101 deny-default permissions, legal states, and owner-controlled gates.

Application permissions and signed capability leases are separate checks. A
human gate resolves a blocker; it never supplies payment/password automation or
grants new tool authority. Authentication of the owner is the API's boundary.
"""
from __future__ import annotations

import hashlib
import json
import math
from urllib.parse import urlsplit

from .policy import PolicyError
from .storage import canonical_json, now, uid


SCHEMA = """
CREATE TABLE IF NOT EXISTS permissions(
 id TEXT PRIMARY KEY, principal TEXT NOT NULL, capability TEXT NOT NULL,
 resource TEXT NOT NULL, scope_json TEXT NOT NULL, expires_at REAL,
 effect TEXT NOT NULL CHECK(effect IN ('ALLOW','DENY')), reason TEXT NOT NULL,
 created_at REAL NOT NULL, revoked_at REAL);
CREATE INDEX IF NOT EXISTS permissions_lookup ON permissions(principal,capability,resource);
CREATE TABLE IF NOT EXISTS human_gates(
 id TEXT PRIMARY KEY, kind TEXT NOT NULL, mission_id TEXT REFERENCES missions(id),
 principal TEXT NOT NULL, context_json TEXT NOT NULL, reason TEXT NOT NULL,
 status TEXT NOT NULL, blocked_from TEXT, resume_state TEXT,
 created_at REAL NOT NULL, expires_at REAL NOT NULL, decided_at REAL,
 decided_by TEXT, resolution_json TEXT, approval_id TEXT REFERENCES approvals(id));
CREATE INDEX IF NOT EXISTS gates_mission ON human_gates(mission_id,status);
"""

STATE_MACHINES = {
    "jobs": {
        "PENDING": {"RUNNING", "BLOCKED", "CANCELLED"},
        "BLOCKED": {"PENDING", "CANCELLED"},
        "RUNNING": {"DONE", "RETRY", "FAILED", "WAITING_HUMAN", "CANCELLED"},
        "RETRY": {"RUNNING", "FAILED", "CANCELLED"},
        "WAITING_HUMAN": {"PENDING", "RETRY", "CANCELLED"},
        "FAILED": {"DEAD_LETTER"}, "DEAD_LETTER": set(), "DONE": set(), "CANCELLED": set(),
    },
    "approvals": {
        "PENDING": {"APPROVED", "REJECTED", "EXPIRED", "CANCELLED"},
        "APPROVED": {"EXECUTING", "EXPIRED", "CANCELLED"},
        "EXECUTING": {"EXECUTED", "FAILED"},
        "EXECUTED": set(), "FAILED": set(), "REJECTED": set(), "EXPIRED": set(), "CANCELLED": set(),
    },
    "leases": {"ACTIVE": {"REVOKED", "EXPIRED"}, "REVOKED": set(), "EXPIRED": set()},
    "provider_health": {
        state: {"UNCONFIGURED", "UNKNOWN", "UP", "DOWN", "DEGRADED"} - {state}
        for state in ("UNCONFIGURED", "UNKNOWN", "UP", "DOWN", "DEGRADED")
    },
    "commitments": {
        "OPEN": {"ACTIVE", "BLOCKED", "OVERDUE", "FULFILLED", "CANCELLED"},
        "ACTIVE": {"BLOCKED", "OVERDUE", "FULFILLED", "CANCELLED"},
        "BLOCKED": {"ACTIVE", "OVERDUE", "FULFILLED", "CANCELLED"},
        "OVERDUE": {"ACTIVE", "BLOCKED", "FULFILLED", "CANCELLED"},
        "FULFILLED": set(), "CANCELLED": set(),
    },
}


def validate_transition(domain, old, new):
    aliases = {"job": "jobs", "approval": "approvals", "lease": "leases", "commitment": "commitments", "providerhealth": "provider_health"}
    domain = aliases.get(domain, domain)
    if domain not in STATE_MACHINES or new not in STATE_MACHINES[domain].get(old, set()):
        raise ValueError(f"Illegal {domain} transition {old} -> {new}")
    return new


transitions = validate_transition


def redacted(store, value):
    """Use the configured local secret store for persisted public telemetry."""
    from .secrets import redact
    return getattr(store, "redactor", redact)(value)


def audit(connection, kind, payload, trace_id="", redactor=None):
    """Append in the mutation's transaction using the legacy hash body format."""
    if redactor is None:
        try:
            from .secrets import redact
            redactor = redact
        except ImportError:
            redactor = _public_context
    payload = redactor(payload)
    previous = connection.execute("SELECT hash FROM events ORDER BY id DESC LIMIT 1").fetchone()
    record = dict(trace_id=trace_id, type=kind, payload_json=canonical_json(payload),
                  created_at=now(), prev_hash=previous[0] if previous else "0" * 64)
    record["hash"] = hashlib.sha256(canonical_json(record).encode()).hexdigest()
    cursor = connection.execute(
        "INSERT INTO events(trace_id,type,payload_json,created_at,prev_hash,hash) VALUES(?,?,?,?,?,?)",
        tuple(record[key] for key in ("trace_id", "type", "payload_json", "created_at", "prev_hash", "hash")),
    )
    return {**record, "id": cursor.lastrowid}


def _bounded(value, name, maximum=300):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum or any(ord(c) < 32 for c in value):
        raise ValueError(f"{name} must be a nonempty bounded string")
    return value


def _public_context(value):
    """Keep gate context useful without persisting submitted credentials."""
    sensitive = {"password", "token", "api_key", "secret", "authorization", "cookie", "otp", "pin", "selfie"}
    if isinstance(value, dict):
        return {str(key): "[REDACTED]" if str(key).lower() in sensitive else _public_context(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_public_context(item) for item in value]
    return value


class Permissions:
    def __init__(self, store):
        self.store = store
        with store.connect() as connection:
            connection.executescript(SCHEMA)

    def grant(self, principal, capability, resource="*", scope=None, expires_at=None, effect="ALLOW", reason=""):
        principal = _bounded(principal, "Principal")
        capability, resource = _bounded(capability, "Capability"), _bounded(resource, "Resource", 2048)
        effect = str(effect).upper()
        if effect not in {"ALLOW", "DENY"}:
            raise ValueError("Permission effect must be ALLOW or DENY")
        if not isinstance(scope or {}, dict):
            raise ValueError("Permission scope must be a mapping")
        if expires_at is not None and (isinstance(expires_at, bool) or not isinstance(expires_at, (int, float)) or not math.isfinite(expires_at) or expires_at <= now()):
            raise ValueError("Permission expiry must be a future timestamp")
        encoded = canonical_json(scope or {})
        if len(encoded) > 20000 or not isinstance(reason, str) or len(reason) > 4000:
            raise ValueError("Permission scope/reason exceeds its limit")
        reason = redacted(self.store, reason)
        row = dict(id=uid(), principal=principal, capability=capability, resource=resource,
                   scope_json=encoded, expires_at=expires_at, effect=effect, reason=reason,
                   created_at=now(), revoked_at=None)
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("INSERT INTO permissions VALUES(?,?,?,?,?,?,?,?,?,?)", tuple(row.values()))
            audit(connection, "PERMISSION_GRANTED", {"id": row["id"], "principal": principal, "capability": capability, "effect": effect})
        return {**row, "scope": scope or {}}

    def revoke(self, permission_id):
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            changed = connection.execute("UPDATE permissions SET revoked_at=? WHERE id=? AND revoked_at IS NULL", (now(), permission_id)).rowcount
            if changed:
                audit(connection, "PERMISSION_REVOKED", {"id": permission_id})
        return {"id": permission_id, "revoked": bool(changed)}

    @staticmethod
    def _scope_matches(rule, resource, context, deny=False):
        for key, allowed in rule.items():
            actual = context.get(key)
            if resource != "*" and key in {"source_ids", "mission_ids", "resources", "tools"}:
                actual = resource
            if resource != "*" and key == "domains":
                actual = urlsplit(resource).hostname or resource
            if isinstance(allowed, list):
                if isinstance(actual, list):
                    if not actual or (not any(item in allowed for item in actual) if deny else any(item not in allowed for item in actual)):
                        return False
                elif actual not in allowed:
                    return False
            elif actual != allowed:
                return False
        return True

    def check(self, principal, capability, resource="*", scope=None):
        principal = _bounded(principal, "Principal")
        capability, resource = _bounded(capability, "Capability"), _bounded(str(resource), "Resource", 2048)
        if not isinstance(scope or {}, dict):
            raise ValueError("Invocation scope must be a mapping")
        rules = self.store.all(
            "SELECT * FROM permissions WHERE principal IN (?, '*') AND capability IN (?, '*') AND resource IN (?, '*') "
            "AND revoked_at IS NULL AND (expires_at IS NULL OR expires_at>?)",
            (principal, capability, resource, now()),
        )
        matching = [row for row in rules if self._scope_matches(json.loads(row["scope_json"]), resource, scope or {}, row["effect"] == "DENY")]
        deny = next((row for row in matching if row["effect"] == "DENY"), None)
        allow = next((row for row in matching if row["effect"] == "ALLOW"), None)
        if deny or not allow:
            raise PolicyError("Permission denied" + (": " + deny["reason"][:200] if deny and deny["reason"] else ""))
        return {**allow, "scope": json.loads(allow["scope_json"]), "authorized": True}

    def check_tool(self, policy, lease_id, principal, capability, target=None, *, resource=None, scope=None):
        if target is None:
            raise PolicyError("A protected tool invocation requires an explicit target")
        lease = policy.check(lease_id, principal, capability, target)
        permission = self.check(principal, capability, str(resource if resource is not None else target), scope)
        return {"lease": lease, "permission": permission, "authorized": True}


class HumanGates:
    KINDS = {"payment", "trial", "password", "login", "2fa", "captcha", "identity", "selfie", "destructive_delete", "security_high_impact", "publication", "owner_review"}
    RESUME_STATES = {"DRAFT", "READY", "ACTIVE", "VERIFYING"}
    TERMINAL = {"DONE", "FAILED", "CANCELLED", "REJECTED", "ROLLED_BACK", "BLOCKED"}

    def __init__(self, store):
        self.store = store
        with store.connect() as connection:
            connection.executescript(SCHEMA)

    def request(self, kind, mission_id=None, principal="master", context=None, reason="", resume_state=None, ttl=86400):
        if kind not in self.KINDS:
            raise ValueError("Unsupported human gate kind")
        principal = _bounded(principal, "Principal")
        if not isinstance(context or {}, dict) or not isinstance(reason, str) or len(reason) > 4000:
            raise ValueError("Invalid human gate context or reason")
        if isinstance(ttl, bool) or not isinstance(ttl, (int, float)) or not math.isfinite(ttl) or not 0 < ttl <= 30 * 86400:
            raise ValueError("Gate expiry must be within 30 days")
        context = redacted(self.store, _public_context(context or {}))
        reason = redacted(self.store, reason)
        encoded = canonical_json(context)
        if len(encoded) > 40000:
            raise ValueError("Gate context is too large")
        identity, approval_id, timestamp = uid(), uid(), now()
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            previous = None
            if mission_id is not None:
                mission = connection.execute("SELECT * FROM missions WHERE id=?", (mission_id,)).fetchone()
                if not mission or mission["status"] in self.TERMINAL:
                    raise ValueError("Human gate needs an unfinished mission")
                previous = mission["status"]
                if previous == "WAITING_HUMAN":
                    earlier = connection.execute("SELECT blocked_from FROM human_gates WHERE mission_id=? AND status='PENDING' ORDER BY created_at LIMIT 1", (mission_id,)).fetchone()
                    previous = earlier[0] if earlier else "ACTIVE"
                resume_state = resume_state or previous
                if resume_state not in self.RESUME_STATES:
                    raise ValueError("Gate cannot resume into an unsafe or terminal state")
                connection.execute("UPDATE missions SET status='WAITING_HUMAN',next_action='Owner decision required',next_check_at=NULL,updated_at=? WHERE id=?", (timestamp, mission_id))
            elif resume_state is not None:
                raise ValueError("A standalone gate has no mission state to resume")
            preview = canonical_json({"gate_id": identity, "kind": kind, "context": context, "reason": reason,
                                      "manual_only": kind in {"payment", "trial", "password", "login", "2fa", "captcha", "identity", "selfie"}})
            connection.execute("INSERT INTO approvals VALUES(?,?,?,?,?,?,?)", (approval_id, "human." + kind, preview, "PENDING", timestamp, None, timestamp + ttl))
            row = dict(id=identity, kind=kind, mission_id=mission_id, principal=principal, context_json=encoded,
                       reason=reason, status="PENDING", blocked_from=previous, resume_state=resume_state,
                       created_at=timestamp, expires_at=timestamp + ttl, decided_at=None, decided_by=None,
                       resolution_json=None, approval_id=approval_id)
            connection.execute("INSERT INTO human_gates VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", tuple(row.values()))
            audit(connection, "HUMAN_GATE_REQUESTED", {"gate_id": identity, "kind": kind, "mission_id": mission_id, "approval_id": approval_id}, mission_id or "")
        return {**row, "context": context, "automated_sensitive_execution": False}

    def status(self, gate_id):
        row = self.store.one("SELECT * FROM human_gates WHERE id=?", (gate_id,))
        if not row:
            raise ValueError("Human gate not found")
        return {**row, "context": json.loads(row["context_json"]), "resolution": json.loads(row["resolution_json"]) if row["resolution_json"] else None}

    def pending(self):
        return [self.status(row["id"]) for row in self.store.all("SELECT id FROM human_gates WHERE status='PENDING' ORDER BY created_at")]

    def decide(self, gate_id, approved, *, owner, resolution=None):
        if owner not in {"master", "owner"} or not isinstance(approved, bool):
            raise PolicyError("An explicit authenticated owner decision is required")
        if not isinstance(resolution or {}, dict):
            raise ValueError("Gate resolution must be a mapping")
        resolution_json = canonical_json(redacted(self.store, _public_context(resolution or {})))
        if len(resolution_json) > 40000:
            raise ValueError("Gate resolution is too large")
        resumed = False
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            gate = connection.execute("SELECT * FROM human_gates WHERE id=?", (gate_id,)).fetchone()
            if not gate or gate["status"] != "PENDING":
                raise ValueError("Human gate is not pending")
            if gate["expires_at"] <= now():
                state = "EXPIRED"
            else:
                state = "APPROVED" if approved else "REJECTED"
            validate_transition("approvals", "PENDING", state)
            timestamp = now()
            connection.execute("UPDATE human_gates SET status=?,decided_at=?,decided_by=?,resolution_json=? WHERE id=?", (state, timestamp, owner, resolution_json, gate_id))
            connection.execute("UPDATE approvals SET status=?,decided_at=? WHERE id=? AND status='PENDING'", (state, timestamp, gate["approval_id"]))
            if gate["mission_id"]:
                mission = connection.execute("SELECT status FROM missions WHERE id=?", (gate["mission_id"],)).fetchone()
                pending = connection.execute("SELECT 1 FROM human_gates WHERE mission_id=? AND status='PENDING' LIMIT 1", (gate["mission_id"],)).fetchone()
                if mission and mission[0] == "WAITING_HUMAN" and not pending:
                    rejected = connection.execute("SELECT 1 FROM human_gates WHERE mission_id=? AND status IN ('REJECTED','EXPIRED') LIMIT 1", (gate["mission_id"],)).fetchone()
                    resumed = state == "APPROVED" and not rejected
                    next_state = gate["resume_state"] if resumed else "BLOCKED"
                    connection.execute("UPDATE missions SET status=?,next_action=?,next_check_at=?,updated_at=? WHERE id=?", (next_state, "Continue safe queued work" if resumed else "Owner must resolve rejected or expired blocker", timestamp if resumed else None, timestamp, gate["mission_id"]))
            audit(connection, "HUMAN_GATE_DECIDED", {"gate_id": gate_id, "status": state, "owner": owner, "resumed": resumed, "automated_sensitive_execution": False}, gate["mission_id"] or "")
        return {**self.status(gate_id), "resumed": resumed, "automated_sensitive_execution": False}
