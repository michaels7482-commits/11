"""Durable detectives, scoped delegation, dependencies and bounded recovery.

These are application workers and records, not operating-system sandboxes.
Delegation never widens a parent's permission or signed lease. Result receipts
are backed by checked evidence; callers supply actual acceptance telemetry.
"""
from __future__ import annotations

import hashlib
import asyncio
import inspect
import json
import math
import re

from .governance import audit, redacted, validate_transition
from .policy import PolicyError, safe_path
from .storage import canonical_json, now, uid


SCHEMA = """
CREATE TABLE IF NOT EXISTS detectives(
 id TEXT PRIMARY KEY, name TEXT NOT NULL, parent_id TEXT REFERENCES detectives(id),
 mission_id TEXT REFERENCES missions(id), principal TEXT UNIQUE NOT NULL,
 status TEXT NOT NULL, depth INTEGER NOT NULL, max_children INTEGER NOT NULL,
 max_concurrency INTEGER NOT NULL, created_at REAL NOT NULL, updated_at REAL NOT NULL);
CREATE INDEX IF NOT EXISTS detective_parent ON detectives(parent_id,status);
CREATE TABLE IF NOT EXISTS workers(
 id TEXT PRIMARY KEY, detective_id TEXT REFERENCES detectives(id), status TEXT NOT NULL,
 last_heartbeat REAL NOT NULL, heartbeat_timeout REAL NOT NULL,
 max_concurrency INTEGER NOT NULL, created_at REAL NOT NULL, updated_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS detective_jobs(
 job_id TEXT PRIMARY KEY REFERENCES jobs(id), detective_id TEXT NOT NULL REFERENCES detectives(id),
 worker_id TEXT REFERENCES workers(id), timeout_seconds REAL NOT NULL,
 started_at REAL, cancelled_at REAL, idempotency_key TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS job_dependencies(
 job_id TEXT NOT NULL REFERENCES jobs(id), depends_on TEXT NOT NULL REFERENCES jobs(id),
 created_at REAL NOT NULL, PRIMARY KEY(job_id,depends_on), CHECK(job_id<>depends_on));
CREATE TABLE IF NOT EXISTS checkpoints(
 job_id TEXT NOT NULL REFERENCES jobs(id), key TEXT NOT NULL, data_json TEXT NOT NULL,
 created_at REAL NOT NULL, updated_at REAL NOT NULL, PRIMARY KEY(job_id,key));
CREATE TABLE IF NOT EXISTS dead_letters(
 id TEXT PRIMARY KEY, job_id TEXT UNIQUE NOT NULL REFERENCES jobs(id), reason TEXT NOT NULL,
 attempts INTEGER NOT NULL, checkpoint_json TEXT NOT NULL, created_at REAL NOT NULL,
 resolved_at REAL);
CREATE TABLE IF NOT EXISTS job_receipts(
 id TEXT PRIMARY KEY, idempotency_key TEXT UNIQUE NOT NULL, job_id TEXT NOT NULL REFERENCES jobs(id),
 result_json TEXT NOT NULL, fingerprint TEXT NOT NULL, evidence_id TEXT NOT NULL REFERENCES evidence(id),
 created_at REAL NOT NULL);
"""


class DetectiveFramework:
    MAX_DEPTH = 8
    SENSITIVE_CAPABILITIES = {"payment.execute", "trial.start", "password.fill", "identity.submit", "captcha.bypass"}

    def __init__(self, store, policy, permissions):
        self.store, self.policy, self.permissions = store, policy, permissions
        with store.connect() as connection:
            connection.executescript(SCHEMA)

    def spawn(self, name, mission_id=None, parent_id=None, detective_id=None, max_concurrency=1, max_children=8):
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 200:
            raise ValueError("Detective name must be 1..200 characters")
        for value in (max_concurrency, max_children):
            if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 32:
                raise ValueError("Detective limits must be integers from 1 to 32")
        identity = detective_id or uid()
        if not isinstance(identity, str) or not 1 <= len(identity) <= 200:
            raise ValueError("Invalid detective identifier")
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute("SELECT * FROM detectives WHERE id=?", (identity,)).fetchone()
            if existing:
                if existing["mission_id"] != mission_id or existing["parent_id"] != parent_id:
                    raise ValueError("Detective identifier already belongs to another delegation")
                return dict(existing)
            depth = 0
            if parent_id:
                parent = connection.execute("SELECT * FROM detectives WHERE id=?", (parent_id,)).fetchone()
                if not parent or parent["status"] != "ACTIVE":
                    raise PolicyError("Delegating detective is unavailable or cancelled")
                depth = parent["depth"] + 1
                if depth > self.MAX_DEPTH:
                    raise PolicyError("Delegation depth limit reached")
                child_count = connection.execute("SELECT COUNT(*) FROM detectives WHERE parent_id=? AND status='ACTIVE'", (parent_id,)).fetchone()[0]
                if child_count >= parent["max_children"]:
                    raise PolicyError("Parent detective child limit reached")
                mission_id = mission_id or parent["mission_id"]
            if mission_id and not connection.execute("SELECT id FROM missions WHERE id=?", (mission_id,)).fetchone():
                raise ValueError("Unknown mission")
            timestamp = now()
            row = dict(id=identity, name=name.strip(), parent_id=parent_id, mission_id=mission_id,
                       principal="detective:" + identity, status="ACTIVE", depth=depth,
                       max_children=max_children, max_concurrency=max_concurrency,
                       created_at=timestamp, updated_at=timestamp)
            connection.execute("INSERT INTO detectives VALUES(?,?,?,?,?,?,?,?,?,?,?)", tuple(row.values()))
            audit(connection, "DETECTIVE_SPAWNED", {"id": identity, "parent_id": parent_id, "mission_id": mission_id}, mission_id or "")
        return row

    create_detective = spawn

    def list(self):
        return self.store.all("SELECT * FROM detectives ORDER BY created_at,id")

    def detail(self, detective_id):
        row = self.store.one("SELECT * FROM detectives WHERE id=?", (detective_id,))
        if not row:
            raise ValueError("Detective not found")
        return {**row, "children": self.store.all("SELECT * FROM detectives WHERE parent_id=? ORDER BY created_at", (detective_id,)),
                "jobs": self.store.all("SELECT j.*,dj.worker_id,dj.timeout_seconds,dj.idempotency_key FROM jobs j JOIN detective_jobs dj ON dj.job_id=j.id WHERE dj.detective_id=?", (detective_id,))}

    def delegate(self, parent_id, name, *, capabilities=None, scope=None, parent_lease_id=None, ttl=None, mission_id=None):
        parent = self.detail(parent_id)
        capabilities, scope = capabilities or [], scope or {}
        if capabilities and not parent_lease_id:
            raise PolicyError("Authority delegation requires the parent's signed lease")
        checked = []
        remaining = None
        for capability in capabilities:
            if capability in self.SENSITIVE_CAPABILITIES:
                raise PolicyError("Sensitive actions cannot be delegated for automated execution")
            field = "source_ids" if capability == "source.fetch" else "domains" if capability.startswith("browser.") else "mission_ids" if capability == "report.export" else "resources"
            targets = scope.get(field, [])
            if not isinstance(targets, list) or not targets:
                raise PolicyError("Delegation requires explicit scoped targets")
            for target in targets:
                authority = self.permissions.check_tool(self.policy, parent_lease_id, parent["principal"], capability, target, scope=scope)
                permission_expiry = authority["permission"]["expires_at"]
                expires = min(authority["lease"]["expires_at"], permission_expiry) if permission_expiry else authority["lease"]["expires_at"]
                remaining = min(remaining, expires - now()) if remaining is not None else expires - now()
                checked.append((capability, target, expires, authority["permission"]["scope"]))
        duration = None
        if capabilities:
            duration = min(float(ttl) if ttl is not None else self.policy.settings.lease_seconds, remaining)
            if not math.isfinite(duration) or not 0 < duration <= 3600:
                raise PolicyError("Parent authority expired during delegation")
        child = self.spawn(name, mission_id=mission_id or parent["mission_id"], parent_id=parent_id)
        if capabilities:
            lease = self.policy.grant(child["principal"], capabilities, scope, ttl=duration)
            for capability, target, expires, permission_scope in checked:
                self.permissions.grant(child["principal"], capability, target, scope=permission_scope, expires_at=min(expires, lease["expires_at"]), reason="Scoped parent delegation")
            child["lease"] = lease
        return child

    def bind_job(self, job_id, detective_id, timeout_seconds=None, idempotency_key=None):
        timeout_seconds = timeout_seconds if timeout_seconds is not None else self.policy.settings.job_timeout
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or not math.isfinite(timeout_seconds) or not 0 < timeout_seconds <= 3600:
            raise ValueError("Job timeout must be positive and at most one hour")
        detective, job = self.detail(detective_id), self.store.one("SELECT * FROM jobs WHERE id=?", (job_id,))
        if not job or detective["status"] != "ACTIVE" or (detective["mission_id"] and detective["mission_id"] != job["mission_id"]):
            raise ValueError("Job and active detective must belong to the same mission")
        key = idempotency_key or "job:" + job_id
        if not isinstance(key, str) or not key or len(key) > 300:
            raise ValueError("Invalid idempotency key")
        with self.store.connect() as connection:
            connection.execute("INSERT OR IGNORE INTO detective_jobs VALUES(?,?,?,?,?,?,?)", (job_id, detective_id, None, float(timeout_seconds), None, None, key))
            row = connection.execute("SELECT * FROM detective_jobs WHERE job_id=?", (job_id,)).fetchone()
            if row["detective_id"] != detective_id or row["idempotency_key"] != key:
                raise ValueError("Job is already assigned with a different identity")
        return dict(row)

    assign = bind_job

    @staticmethod
    def claim_predicate(alias="j"):
        if not isinstance(alias, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", alias):
            raise ValueError("Invalid SQL job alias")
        return (
            f"NOT EXISTS (SELECT 1 FROM job_dependencies dep JOIN jobs prerequisite ON prerequisite.id=dep.depends_on WHERE dep.job_id={alias}.id AND prerequisite.status<>'DONE') "
            f"AND NOT EXISTS (SELECT 1 FROM detective_jobs assigned JOIN detectives d ON d.id=assigned.detective_id WHERE assigned.job_id={alias}.id AND (d.status<>'ACTIVE' OR "
            "(SELECT COUNT(*) FROM detective_jobs busy JOIN jobs running ON running.id=busy.job_id WHERE busy.detective_id=d.id AND running.status='RUNNING')>=d.max_concurrency))"
        )

    dependency_predicate = claim_predicate

    def eligible(self, job_id):
        return bool(self.store.one("SELECT j.id FROM jobs j WHERE j.id=? AND " + self.claim_predicate(), (job_id,)))

    def validate_workflow_graph(self):
        rows = self.store.all(
            "SELECT d.job_id,d.depends_on,j.mission_id AS job_mission,p.mission_id AS prerequisite_mission "
            "FROM job_dependencies d "
            "LEFT JOIN jobs j ON j.id=d.job_id "
            "LEFT JOIN jobs p ON p.id=d.depends_on"
        )
        graph = {}
        for row in rows:
            if not row["job_mission"] or not row["prerequisite_mission"]:
                raise PolicyError("Invalid workflow graph: dependency references a missing job")
            if row["job_mission"] != row["prerequisite_mission"]:
                raise PolicyError("Invalid workflow graph: dependencies cannot cross mission boundaries")
            graph.setdefault(row["job_id"], set()).add(row["depends_on"])
            graph.setdefault(row["depends_on"], set())
        visiting, visited = set(), set()
        def walk(node):
            if node in visiting:
                raise PolicyError("Invalid workflow graph: dependency cycle detected")
            if node in visited:
                return
            visiting.add(node)
            for nxt in graph.get(node, ()):
                walk(nxt)
            visiting.remove(node)
            visited.add(node)
        for node in tuple(graph):
            walk(node)
        return {"valid": True, "nodes": len(graph), "edges": len(rows)}

    def add_dependency(self, job_id, depends_on):
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            if job_id == depends_on:
                raise ValueError("Dependency requires two distinct existing jobs")
            jobs = [connection.execute("SELECT id,mission_id FROM jobs WHERE id=?", (identity,)).fetchone() for identity in (job_id, depends_on)]
            if not all(jobs):
                raise ValueError("Dependency requires two distinct existing jobs")
            if jobs[0]["mission_id"] != jobs[1]["mission_id"]:
                raise ValueError("Job dependency requires jobs from the same mission")
            cyclic = connection.execute(
                "WITH RECURSIVE ancestors(id) AS (SELECT ? UNION SELECT d.depends_on FROM job_dependencies d JOIN ancestors a ON d.job_id=a.id) SELECT 1 FROM ancestors WHERE id=? LIMIT 1",
                (depends_on, job_id),
            ).fetchone()
            if cyclic:
                raise ValueError("Job dependency would create a cycle")
            changed = connection.execute("INSERT OR IGNORE INTO job_dependencies VALUES(?,?,?)", (job_id, depends_on, now())).rowcount
            if changed:
                audit(connection, "JOB_DEPENDENCY_ADDED", {"job_id": job_id, "depends_on": depends_on})
        return {"job_id": job_id, "depends_on": depends_on}

    def checkpoint(self, job_id, key, data):
        if not isinstance(key, str) or not key or len(key) > 200:
            raise ValueError("Checkpoint key must be bounded text")
        data = redacted(self.store, data)
        encoded = canonical_json(data)
        if len(encoded) > 200000:
            raise ValueError("Checkpoint is too large")
        timestamp = now()
        with self.store.connect() as connection:
            connection.execute("INSERT INTO checkpoints VALUES(?,?,?,?,?) ON CONFLICT(job_id,key) DO UPDATE SET data_json=excluded.data_json,updated_at=excluded.updated_at", (job_id, key, encoded, timestamp, timestamp))
        return {"job_id": job_id, "key": key, "data": data, "updated_at": timestamp}

    def checkpoints(self, job_id):
        return {row["key"]: json.loads(row["data_json"]) for row in self.store.all("SELECT * FROM checkpoints WHERE job_id=? ORDER BY key", (job_id,))}

    def resume_contract(self, job_id):
        job = self.store.one("SELECT id,mission_id,status,attempts,max_attempts FROM jobs WHERE id=?", (job_id,))
        if not job:
            raise ValueError("Job not found")
        mission = self.store.one("SELECT id,title,status,next_action FROM missions WHERE id=?", (job["mission_id"],))
        saved = self.checkpoints(job_id)
        latest = self.store.one("SELECT key,data_json,updated_at FROM checkpoints WHERE job_id=? ORDER BY updated_at DESC,key DESC LIMIT 1", (job_id,))
        where = None
        if latest:
            where = {"checkpoint_key": latest["key"], "data": json.loads(latest["data_json"])}
            next_action = f"Resume from checkpoint '{latest['key']}' without restarting completed work"
        else:
            next_action = mission["next_action"] or "Continue the next eligible job step without restarting the mission"
        return {
            "job_id": job_id,
            "mission_id": job["mission_id"],
            "mission_title": mission["title"],
            "mission_status": mission["status"],
            "job_status": job["status"],
            "where_i_was": where,
            "what_is_saved": saved,
            "next_action": next_action,
            "attempts": job["attempts"],
            "max_attempts": job["max_attempts"],
        }

    def register_worker(self, detective_id=None, worker_id=None, max_concurrency=1, heartbeat_timeout=60):
        if isinstance(max_concurrency, bool) or not isinstance(max_concurrency, int) or not 1 <= max_concurrency <= 32:
            raise ValueError("Worker concurrency must be 1..32")
        if not isinstance(heartbeat_timeout, (int, float)) or not math.isfinite(heartbeat_timeout) or not 0 < heartbeat_timeout <= 3600:
            raise ValueError("Heartbeat timeout must be positive and at most one hour")
        identity, timestamp = worker_id or uid(), now()
        if detective_id:
            self.detail(detective_id)
        with self.store.connect() as connection:
            connection.execute("INSERT OR IGNORE INTO workers VALUES(?,?,?,?,?,?,?,?)", (identity, detective_id, "IDLE", timestamp, heartbeat_timeout, max_concurrency, timestamp, timestamp))
            row = connection.execute("SELECT * FROM workers WHERE id=?", (identity,)).fetchone()
            if row["detective_id"] != detective_id:
                raise ValueError("Worker identity belongs to another detective")
        return dict(row)

    def heartbeat(self, worker_id, status="IDLE"):
        status = {"RUNNING": "BUSY", "ACTIVE": "BUSY", "UP": "IDLE"}.get(status, status)
        if status not in {"IDLE", "BUSY", "STOPPED", "DOWN"}:
            raise ValueError("Invalid worker heartbeat state")
        changed = self.store.execute("UPDATE workers SET status=?,last_heartbeat=?,updated_at=? WHERE id=?", (status, now(), now(), worker_id))
        if not changed:
            raise ValueError("Worker is not registered")
        return self.store.one("SELECT * FROM workers WHERE id=?", (worker_id,))

    def mark_running(self, job_id, worker_id):
        if not self.store.one("SELECT id FROM workers WHERE id=?", (worker_id,)):
            raise ValueError("Worker is not registered")
        self.store.execute("UPDATE detective_jobs SET worker_id=?,started_at=? WHERE job_id=?", (worker_id, now(), job_id))
        self.heartbeat(worker_id, "BUSY")

    def claim(self, worker_id):
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            worker = connection.execute("SELECT * FROM workers WHERE id=?", (worker_id,)).fetchone()
            if not worker or worker["status"] in {"STOPPED", "DOWN"} or worker["last_heartbeat"] + worker["heartbeat_timeout"] <= now():
                raise ValueError("Worker requires a live heartbeat")
            busy = connection.execute("SELECT COUNT(*) FROM detective_jobs dj JOIN jobs j ON j.id=dj.job_id WHERE dj.worker_id=? AND j.status='RUNNING'", (worker_id,)).fetchone()[0]
            if busy >= worker["max_concurrency"]:
                return None
            query = "SELECT j.* FROM jobs j JOIN missions m ON m.id=j.mission_id JOIN detective_jobs dj ON dj.job_id=j.id WHERE j.status IN ('PENDING','RETRY') AND j.attempts<j.max_attempts AND j.available_at<=? AND m.status IN ('READY','ACTIVE') AND " + self.claim_predicate()
            args = [now()]
            if worker["detective_id"]:
                query += " AND dj.detective_id=?"
                args.append(worker["detective_id"])
            query += " ORDER BY m.priority DESC,j.created_at,j.id LIMIT 1"
            job = connection.execute(query, args).fetchone()
            if not job:
                return None
            timestamp = now()
            connection.execute("UPDATE jobs SET status='RUNNING',attempts=attempts+1,locked_until=? WHERE id=?", (timestamp + self.policy.settings.lease_seconds, job["id"]))
            connection.execute("UPDATE detective_jobs SET worker_id=?,started_at=? WHERE job_id=?", (worker_id, timestamp, job["id"]))
            connection.execute("UPDATE workers SET status='BUSY',last_heartbeat=?,updated_at=? WHERE id=?", (timestamp, timestamp, worker_id))
            audit(connection, "WORKER_JOB_CLAIMED", {"job_id": job["id"], "worker_id": worker_id}, job["mission_id"])
            return dict(connection.execute("SELECT * FROM jobs WHERE id=?", (job["id"],)).fetchone())

    def deadletter(self, job_id, error):
        job = self.store.one("SELECT * FROM jobs WHERE id=?", (job_id,))
        if not job:
            raise ValueError("Unknown failed job")
        row = dict(id=uid(), job_id=job_id, reason=redacted(self.store, str(error))[:500], attempts=job["attempts"],
                   checkpoint_json=canonical_json(self.checkpoints(job_id)), created_at=now(), resolved_at=None)
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("INSERT OR IGNORE INTO dead_letters VALUES(?,?,?,?,?,?,?)", tuple(row.values()))
            stored = dict(connection.execute("SELECT * FROM dead_letters WHERE job_id=?", (job_id,)).fetchone())
            audit(connection, "JOB_DEAD_LETTERED", {"job_id": job_id, "dead_letter_id": stored["id"]}, job["mission_id"])
        return stored

    record_deadletter = deadletter

    def deadletters(self):
        return self.store.all("SELECT * FROM dead_letters WHERE resolved_at IS NULL ORDER BY created_at")

    def fail(self, job_id, error, retryable=True):
        error = redacted(self.store, str(error))[:500]
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            job = connection.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not job or job["status"] != "RUNNING":
                raise ValueError("Only a running job can fail")
            exhausted = not retryable or job["attempts"] >= job["max_attempts"]
            state = "FAILED" if exhausted else "RETRY"
            validate_transition("jobs", "RUNNING", state)
            connection.execute("UPDATE jobs SET status=?,last_error=?,locked_until=NULL,available_at=?,finished_at=? WHERE id=?", (state, error, now() + min(300, 2 ** min(job["attempts"], 8)), now() if exhausted else None, job_id))
            audit(connection, "WORKER_JOB_FAILED" if exhausted else "WORKER_JOB_RETRY", {"job_id": job_id, "attempts": job["attempts"]}, job["mission_id"])
        if exhausted:
            self.deadletter(job_id, error)
        return self.store.one("SELECT * FROM jobs WHERE id=?", (job_id,))

    def watchdog(self):
        timestamp = now()
        terminal = []
        # Re-evaluate heartbeat/deadline and change state in the same write
        # transaction. A concurrently renewed heartbeat cannot be overwritten
        # from an earlier observation, nor can cancellation become RETRY.
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            workers_down = connection.execute("UPDATE workers SET status='DOWN',updated_at=? WHERE status NOT IN ('DOWN','STOPPED') AND last_heartbeat+heartbeat_timeout<=?", (timestamp, timestamp)).rowcount
            stale = connection.execute(
                "SELECT j.* FROM jobs j JOIN detective_jobs dj ON dj.job_id=j.id LEFT JOIN workers w ON w.id=dj.worker_id WHERE j.status='RUNNING' AND "
                "((w.id IS NOT NULL AND (w.status IN ('DOWN','STOPPED') OR w.last_heartbeat+w.heartbeat_timeout<=?)) OR "
                "(dj.started_at IS NOT NULL AND dj.started_at+dj.timeout_seconds<=?) OR (j.locked_until IS NOT NULL AND j.locked_until<=?))",
                (timestamp, timestamp, timestamp),
            ).fetchall()
            for job in stale:
                state = "FAILED" if job["attempts"] >= job["max_attempts"] else "RETRY"
                validate_transition("jobs", "RUNNING", state)
                connection.execute("UPDATE jobs SET status=?,last_error=?,locked_until=NULL,available_at=?,finished_at=? WHERE id=?", (state, "Worker heartbeat, lock, or execution deadline expired", timestamp + min(300, 2 ** min(job["attempts"], 8)), timestamp if state == "FAILED" else None, job["id"]))
                audit(connection, "WORKER_JOB_FAILED" if state == "FAILED" else "WORKER_JOB_RETRY", {"job_id": job["id"], "attempts": job["attempts"]}, job["mission_id"])
                if state == "FAILED":
                    terminal.append(job["id"])
        for job_id in terminal:
            self.deadletter(job_id, "Worker heartbeat, lock, or execution deadline expired")
        return {"workers_down": workers_down, "jobs_recovered": len(stale), "dead_letters": len(self.deadletters())}

    def cancel(self, detective_id):
        self.detail(detective_id)
        leases = []
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            descendants = [row[0] for row in connection.execute("WITH RECURSIVE tree(id) AS (SELECT ? UNION ALL SELECT d.id FROM detectives d JOIN tree p ON d.parent_id=p.id) SELECT id FROM tree", (detective_id,))]
            markers = ",".join("?" for _ in descendants)
            jobs = connection.execute("SELECT j.* FROM jobs j JOIN detective_jobs dj ON dj.job_id=j.id WHERE dj.detective_id IN (" + markers + ")", descendants).fetchall()
            connection.execute("UPDATE detectives SET status='CANCELLED',updated_at=? WHERE id IN (" + markers + ")", [now(), *descendants])
            for job in jobs:
                if job["status"] in {"PENDING", "RETRY", "RUNNING", "BLOCKED", "WAITING_HUMAN"}:
                    connection.execute("UPDATE jobs SET status='CANCELLED',locked_until=NULL,finished_at=? WHERE id=?", (now(), job["id"]))
                    connection.execute("UPDATE detective_jobs SET cancelled_at=? WHERE job_id=?", (now(), job["id"]))
                if job["lease_id"]:
                    leases.append(job["lease_id"])
            principals = ["detective:" + identity for identity in descendants]
            leases.extend(row[0] for row in connection.execute("SELECT id FROM leases WHERE revoked_at IS NULL AND subject IN (" + markers + ")", principals))
            connection.execute("UPDATE permissions SET revoked_at=? WHERE principal IN (" + markers + ") AND revoked_at IS NULL", [now(), *principals])
            audit(connection, "DETECTIVE_CANCELLED", {"id": detective_id, "descendants": descendants})
        for lease_id in set(leases):
            self.policy.revoke(lease_id)
        return {"id": detective_id, "status": "CANCELLED", "descendants": descendants, "jobs": len(jobs)}

    def invoke(self, lease_id, principal, capability, target, operation, *args, resource=None, scope=None, **kwargs):
        if capability in self.SENSITIVE_CAPABILITIES or not callable(operation):
            raise PolicyError("This operation cannot be automated")
        self._authorize(lease_id, principal, capability, target, resource=resource, scope=scope)
        self.store.event("TOOL_INVOCATION_STARTED", {"principal": principal, "capability": capability, "target": target})
        result = operation(*args, **kwargs)
        if inspect.isawaitable(result):
            if inspect.iscoroutine(result):
                result.close()
            raise ValueError("Use invoke_async for asynchronous tool operations")
        self.store.event("TOOL_INVOCATION_COMPLETED", {"principal": principal, "capability": capability, "target": target})
        return result

    async def invoke_async(self, lease_id, principal, capability, target, operation, *args, resource=None, scope=None, **kwargs):
        if capability in self.SENSITIVE_CAPABILITIES or not callable(operation):
            raise PolicyError("This operation cannot be automated")
        self._authorize(lease_id, principal, capability, target, resource=resource, scope=scope)
        self.store.event("TOOL_INVOCATION_STARTED", {"principal": principal, "capability": capability, "target": target})
        result = operation(*args, **kwargs)
        if inspect.isawaitable(result):
            async with asyncio.timeout(self.policy.settings.job_timeout):
                result = await result
        self.store.event("TOOL_INVOCATION_COMPLETED", {"principal": principal, "capability": capability, "target": target})
        return result

    def _authorize(self, lease_id, principal, capability, target, resource=None, scope=None):
        detective = self.store.one("SELECT status FROM detectives WHERE principal=?", (principal,))
        if detective and detective["status"] != "ACTIVE":
            raise PolicyError("Detective was cancelled or paused")
        return self.permissions.check_tool(self.policy, lease_id, principal, capability, target, resource=resource, scope=scope)

    def renew_lease(self, lease_id, principal, ttl=None):
        row = self.store.one("SELECT * FROM leases WHERE id=?", (lease_id,))
        if not row:
            raise PolicyError("Lease cannot be renewed")
        capabilities, scope = json.loads(row["capabilities_json"]), json.loads(row["scope_json"])
        duration = self.policy.settings.lease_seconds if ttl is None else ttl
        if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or duration <= 0:
            raise ValueError("Renewal duration must be finite and positive")
        for capability in capabilities:
            field = "source_ids" if capability == "source.fetch" else "domains" if capability.startswith("browser.") else "mission_ids" if capability == "report.export" else "resources"
            targets = scope.get(field, [])
            if not targets:
                raise PolicyError("Renewal requires explicit scoped authority")
            for target in targets:
                authority = self.permissions.check_tool(self.policy, lease_id, principal, capability, target, scope=scope)
                expiry = authority["permission"]["expires_at"]
                if expiry is not None:
                    duration = min(duration, expiry - now())
        renewed = self.policy.grant(principal, capabilities, scope, ttl=duration)
        self.policy.revoke(lease_id)
        self.store.event("LEASE_RENEWED", {"previous_id": lease_id, "lease_id": renewed["id"], "principal": principal})
        return renewed

    def record_result(self, job_id, idempotency_key, result, evidence_id):
        if not isinstance(idempotency_key, str) or not idempotency_key or len(idempotency_key) > 300:
            raise ValueError("A bounded idempotency key is required")
        if not isinstance(result, dict) or not isinstance(result.get("ok"), bool):
            raise ValueError("Execution telemetry must include an actual boolean result")
        result = redacted(self.store, result)
        evidence = self.store.one("SELECT * FROM evidence WHERE id=?", (evidence_id,))
        if not evidence:
            raise ValueError("A receipt requires stored evidence")
        path = safe_path(self.policy.settings.evidence_dir, evidence["path"])
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != evidence["sha256"]:
            raise ValueError("Receipt evidence failed integrity verification")
        encoded = canonical_json(result)
        if len(encoded) > 200000:
            raise ValueError("Execution telemetry is too large")
        fingerprint = hashlib.sha256(canonical_json({"job_id": job_id, "result": result, "evidence_sha256": evidence["sha256"]}).encode()).hexdigest()
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute("SELECT * FROM job_receipts WHERE idempotency_key=?", (idempotency_key,)).fetchone()
            if existing:
                if existing["job_id"] != job_id or existing["fingerprint"] != fingerprint:
                    raise ValueError("Idempotency key was reused for different execution telemetry")
                return {**dict(existing), "result": json.loads(existing["result_json"]), "reused": True}
            if not connection.execute("SELECT id FROM jobs WHERE id=?", (job_id,)).fetchone():
                raise ValueError("Unknown receipt job")
            row = dict(id=uid(), idempotency_key=idempotency_key, job_id=job_id, result_json=encoded,
                       fingerprint=fingerprint, evidence_id=evidence_id, created_at=now())
            connection.execute("INSERT INTO job_receipts VALUES(?,?,?,?,?,?,?)", tuple(row.values()))
            audit(connection, "JOB_RESULT_RECEIPT", {"receipt_id": row["id"], "job_id": job_id, "evidence_id": evidence_id, "fingerprint": fingerprint, "ok": result["ok"]})
        return {**row, "result": result, "reused": False}

    def complete(self, job_id, idempotency_key, result, evidence_id):
        checks = result.get("acceptance_checks") if isinstance(result, dict) else None
        if not isinstance(result, dict) or result.get("ok") is not True or not isinstance(checks, list) or not checks or any(not isinstance(check, dict) or check.get("passed") is not True or not check.get("name") for check in checks):
            raise ValueError("DONE requires successful executable acceptance telemetry")
        job = self.store.one("SELECT * FROM jobs WHERE id=?", (job_id,))
        if not job or job["status"] not in {"RUNNING", "DONE"}:
            raise ValueError("Only a running job can complete")
        receipt = self.record_result(job_id, idempotency_key, result, evidence_id)
        if job["status"] == "RUNNING":
            validate_transition("jobs", "RUNNING", "DONE")
            self.store.execute("UPDATE jobs SET status='DONE',locked_until=NULL,finished_at=?,last_error=NULL WHERE id=? AND status='RUNNING'", (now(), job_id))
        return receipt

    def verify_receipt(self, receipt_id):
        """Check telemetry/evidence against its immutable audited fingerprint."""
        receipt = self.store.one("SELECT * FROM job_receipts WHERE id=?", (receipt_id,))
        if not receipt:
            return {"ok": False, "execution_ok": False, "errors": ["Receipt not found"]}
        errors, result = [], {}
        try:
            result = json.loads(receipt["result_json"])
            evidence = self.store.one("SELECT * FROM evidence WHERE id=?", (receipt["evidence_id"],))
            if not evidence:
                raise ValueError("Evidence not found")
            raw = safe_path(self.policy.settings.evidence_dir, evidence["path"]).read_bytes()
            if hashlib.sha256(raw).hexdigest() != evidence["sha256"]:
                errors.append("Evidence hash mismatch")
            fingerprint = hashlib.sha256(canonical_json({"job_id": receipt["job_id"], "result": result, "evidence_sha256": evidence["sha256"]}).encode()).hexdigest()
            if fingerprint != receipt["fingerprint"]:
                errors.append("Receipt telemetry hash mismatch")
            audited = False
            for event in self.store.all("SELECT payload_json FROM events WHERE type='JOB_RESULT_RECEIPT' AND payload_json LIKE ?", ("%" + receipt_id + "%",)):
                payload = json.loads(event["payload_json"])
                if isinstance(payload, dict) and payload.get("receipt_id") == receipt_id and payload.get("fingerprint") == fingerprint:
                    audited = True
                    break
            if not audited:
                errors.append("Receipt lacks its audited telemetry fingerprint")
            if not self.store.verify_events()["ok"]:
                errors.append("Audit chain failed integrity verification")
        except (OSError, ValueError, KeyError, TypeError):
            errors.append("Receipt or evidence is unreadable")
        checks = result.get("acceptance_checks") if isinstance(result, dict) else None
        execution_ok = isinstance(result, dict) and result.get("ok") is True and isinstance(checks, list) and bool(checks) and all(isinstance(check, dict) and bool(check.get("name")) and check.get("passed") is True for check in checks)
        return {"ok": not errors, "execution_ok": execution_ok, "receipt_id": receipt_id, "evidence_id": receipt["evidence_id"], "errors": errors}
