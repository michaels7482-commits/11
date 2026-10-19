#!/usr/bin/env python3
"""DANI-DIN candidate: fail-closed single-writer handoff for existing V101.

Staging-only orchestrator contract, NOT a replacement runtime or an API client.
Python 3.10+ stdlib; SQLite WAL durable journal; no network, paid provider, or
account access. The sole ENGINE writer must integrate it into existing task DB.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any

SHA_RE = re.compile(r"^[0-9a-f]{64}$")
SIGNALS = frozenset({"credit_exhausted", "rate_limit", "disconnect", "timeout", "worker_crash", "manual_pause"})
COST_MODES = frozenset({"local_free", "existing_entitlement"})


class GateError(RuntimeError):
    pass


def canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


class Governor:
    def __init__(self, filename: str | Path, *, clock=time.time):
        self.filename = str(filename)
        self.clock = clock
        self.db = sqlite3.connect(self.filename, timeout=15, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA busy_timeout=15000")
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS builders (
            id TEXT PRIMARY KEY, adapter TEXT NOT NULL,
            cost_mode TEXT NOT NULL, verified INTEGER NOT NULL DEFAULT 0,
            evidence_sha TEXT NOT NULL DEFAULT '', registered_at REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS tasks (
            task_id TEXT PRIMARY KEY, state TEXT NOT NULL,
            active_builder TEXT, epoch INTEGER NOT NULL,
            lease_until REAL, checkpoint_sha TEXT NOT NULL DEFAULT '',
            last_signal TEXT NOT NULL DEFAULT '',
            standby_builder TEXT, standby_checkpoint_sha TEXT,
            standby_evidence_sha TEXT, updated REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS journal (
            seq INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL,
            kind TEXT NOT NULL, payload TEXT NOT NULL,
            prev_hash TEXT NOT NULL, entry_hash TEXT NOT NULL,
            created REAL NOT NULL
        );
        """)

    def close(self):
        self.db.close()

    def _begin(self):
        self.db.execute("BEGIN IMMEDIATE")

    def _commit(self):
        self.db.execute("COMMIT")

    def _rollback(self):
        self.db.execute("ROLLBACK")

    def _transaction(self, fn):
        self._begin()
        try:
            result = fn()
        except BaseException:
            self._rollback()
            raise
        self._commit()
        return result

    def _journal(self, task: str, kind: str, payload: dict):
        last = self.db.execute("SELECT entry_hash FROM journal ORDER BY seq DESC LIMIT 1").fetchone()
        prev = last[0] if last else "0" * 64
        stamp = self.clock()
        data = canonical({"task_id": task, "kind": kind, "payload": payload, "created": stamp})
        digest = hashlib.sha256((prev + data).encode("utf-8")).hexdigest()
        self.db.execute("INSERT INTO journal(task_id,kind,payload,prev_hash,entry_hash,created) VALUES(?,?,?,?,?,?)",
                        (task, kind, canonical(payload), prev, digest, stamp))
        return digest

    def register(self, builder: str, adapter: str, cost_mode: str, *, verified=False, evidence_sha=""):
        if not builder or not adapter or cost_mode not in COST_MODES:
            raise GateError("builder must be named, and cost must use approved zero-new-spend mode")
        if verified and not SHA_RE.fullmatch(evidence_sha):
            raise GateError("verified builder requires SHA256 of independent preflight receipt")
        if not verified and evidence_sha:
            raise GateError("cannot attach attestation SHA to an unverified builder")

        def op():
            old = self.db.execute("SELECT * FROM builders WHERE id=?", (builder,)).fetchone()
            if old:
                if dict(old)["adapter"] != adapter or old["cost_mode"] != cost_mode:
                    raise GateError("builder identity already registered with different adapter or cost")
                if old["verified"] and not verified:
                    raise GateError("do not silently downgrade verified builder")
                if old["verified"] and old["evidence_sha"] != evidence_sha:
                    raise GateError("new attestation requires explicit new builder id")
                return False
            self.db.execute("INSERT INTO builders VALUES(?,?,?,?,?,?)", (builder, adapter, cost_mode, int(verified), evidence_sha, self.clock()))
            self._journal("__REGISTRY__", "builder_registered", {"builder": builder, "adapter": adapter, "cost": cost_mode, "verified": bool(verified), "evidence_sha": evidence_sha})
            return True
        return self._transaction(op)

    def _builder(self, name: str):
        row = self.db.execute("SELECT * FROM builders WHERE id=?", (name,)).fetchone()
        if not row or not row["verified"] or row["cost_mode"] not in COST_MODES:
            raise GateError("builder not independently verified / zero-new-spend")
        return row

    def create_task(self, task: str):
        if not task or not re.fullmatch(r"[\w-]{3,120}", task):
            raise GateError("task id must be an existing stable canonical ID")
        def op():
            exists = self.db.execute("SELECT 1 FROM tasks WHERE task_id=?", (task,)).fetchone()
            if exists:
                return False  # idempotent duplicate, no extra task
            self.db.execute("INSERT INTO tasks(task_id,state,epoch,updated) VALUES(?,?,?,?)", (task, "NEW", 0, self.clock()))
            self._journal(task, "task_registered", {})
            return True
        return self._transaction(op)

    def _task(self, task: str):
        row = self.db.execute("SELECT * FROM tasks WHERE task_id=?", (task,)).fetchone()
        if not row:
            raise GateError("unknown task; never create implicit second queue")
        return row

    def start(self, task: str, builder: str, lease_seconds: int = 60):
        if not 5 <= lease_seconds <= 3600:
            raise GateError("lease outside bounded range")
        def op():
            self._builder(builder)
            row = self._task(task)
            if row["state"] != "NEW":
                raise GateError("task cannot be started twice; use controlled handoff")
            epoch = row["epoch"] + 1
            until = self.clock() + lease_seconds
            self.db.execute("UPDATE tasks SET active_builder=?,epoch=?,lease_until=?,state='RUNNING',updated=? WHERE task_id=?",
                            (builder, epoch, until, self.clock(), task))
            self._journal(task, "lease_started", {"builder": builder, "epoch": epoch, "lease_until": until})
            return {"task": task, "builder": builder, "fence": epoch, "lease_until": until}
        return self._transaction(op)

    def _owns(self, row, builder: str, fence: int):
        if row["state"] != "RUNNING" or row["active_builder"] != builder or row["epoch"] != fence:
            raise GateError("stale writer rejected by fencing epoch")
        if not row["lease_until"] or row["lease_until"] <= self.clock():
            raise GateError("lease expired: must fail closed, not replay")

    def heartbeat(self, task: str, builder: str, fence: int, lease_seconds: int = 60):
        if not 5 <= lease_seconds <= 3600:
            raise GateError("lease outside bounded range")
        def op():
            row = self._task(task)
            self._owns(row, builder, fence)
            expires = self.clock() + lease_seconds
            self.db.execute("UPDATE tasks SET lease_until=?,updated=? WHERE task_id=?", (expires, self.clock(), task))
            self._journal(task, "lease_heartbeat", {"builder": builder, "fence": fence, "expires": expires})
            return expires
        return self._transaction(op)

    def checkpoint(self, task: str, builder: str, fence: int, artifact: str | Path):
        digest = sha256_file(artifact)
        def op():
            row = self._task(task)
            self._owns(row, builder, fence)
            self.db.execute("UPDATE tasks SET checkpoint_sha=?,updated=? WHERE task_id=?", (digest, self.clock(), task))
            self._journal(task, "checkpoint_recorded", {"builder": builder, "fence": fence, "sha256": digest})
            return digest
        return self._transaction(op)

    def fail(self, task: str, builder: str, fence: int, signal: str):
        if signal not in SIGNALS:
            raise GateError("unsupported failure signal")
        def op():
            row = self._task(task)
            self._owns(row, builder, fence)
            next_epoch = fence + 1 # immediately fence out crashing/429 process
            self.db.execute("UPDATE tasks SET state='HOLD_FOR_QA',active_builder=NULL,lease_until=NULL,epoch=?,last_signal=?,updated=? WHERE task_id=?",
                            (next_epoch, signal, self.clock(), task))
            self._journal(task, "writer_fenced_for_handoff", {"former_builder": builder, "old_fence": fence, "next_epoch": next_epoch, "signal": signal, "checkpoint_sha": row["checkpoint_sha"]})
            return {"state": "HOLD_FOR_QA", "fenced_epoch": next_epoch, "checkpoint_sha": row["checkpoint_sha"]}
        return self._transaction(op)

    def expire(self, task: str):
        """Supervisor-only sweep: fence a lease that really expired (never launch standby)."""
        def op():
            row = self._task(task)
            if row["state"] != "RUNNING" or not row["lease_until"] or row["lease_until"] > self.clock():
                return False
            epoch = row["epoch"] + 1
            self.db.execute("UPDATE tasks SET state='HOLD_FOR_QA',active_builder=NULL,lease_until=NULL,epoch=?,last_signal='lease_expired',updated=? WHERE task_id=?",
                            (epoch, self.clock(), task))
            self._journal(task, "lease_expired_writer_fenced", {"builder": row["active_builder"], "former_epoch": row["epoch"], "fenced_epoch": epoch, "checkpoint_sha": row["checkpoint_sha"]})
            return True
        return self._transaction(op)

    def prepare_standby(self, task: str, builder: str, checkpoint_artifact: str | Path, evidence_sha: str):
        if not SHA_RE.fullmatch(evidence_sha):
            raise GateError("standby independent isolated QA receipt SHA required")
        digest = sha256_file(checkpoint_artifact)
        def op():
            row = self._task(task)
            b = self._builder(builder)
            if row["state"] != "HOLD_FOR_QA" or not row["checkpoint_sha"]:
                raise GateError("no paused task with durable checkpoint")
            if digest != row["checkpoint_sha"]:
                raise GateError("checkpoint mismatch on fallback builder")
            if evidence_sha == b["evidence_sha"]:
                raise GateError("QA must be independent from builder preflight")
            self.db.execute("UPDATE tasks SET standby_builder=?,standby_checkpoint_sha=?,standby_evidence_sha=?,updated=? WHERE task_id=?",
                            (builder, digest, evidence_sha, self.clock(), task))
            self._journal(task, "standby_prepared", {"builder": builder, "checkpoint_sha": digest, "qa_receipt_sha": evidence_sha, "cost_mode": b["cost_mode"]})
            return {"state": "STANDBY_READY_NOT_RUNNING", "builder": builder, "sha256": digest}
        return self._transaction(op)

    def promote(self, task: str, builder: str, *, owner_policy_receipt_sha: str, qa_receipt_sha: str, lease_seconds: int = 60):
        if not SHA_RE.fullmatch(owner_policy_receipt_sha) or not SHA_RE.fullmatch(qa_receipt_sha):
            raise GateError("missing explicit verified owner policy / QA receipts")
        if not 5 <= lease_seconds <= 3600:
            raise GateError("lease outside bounded range")
        def op():
            row = self._task(task)
            self._builder(builder)
            if row["state"] != "HOLD_FOR_QA" or row["standby_builder"] != builder:
                raise GateError("no matching paused writer+standby approval")
            if row["standby_evidence_sha"] != qa_receipt_sha or row["standby_checkpoint_sha"] != row["checkpoint_sha"]:
                raise GateError("stale or mismatched independent QA")
            if owner_policy_receipt_sha == qa_receipt_sha:
                raise GateError("owner policy and QA must have separate evidence")
            epoch = row["epoch"] + 1
            expires = self.clock() + lease_seconds
            self.db.execute("UPDATE tasks SET state='RUNNING',active_builder=?,epoch=?,lease_until=?,updated=? WHERE task_id=?",
                            (builder, epoch, expires, self.clock(), task))
            self._journal(task, "standby_promoted", {"builder": builder, "epoch": epoch, "owner_policy_receipt_sha": owner_policy_receipt_sha, "qa_receipt_sha": qa_receipt_sha})
            return {"task": task, "builder": builder, "fence": epoch, "lease_until": expires}
        return self._transaction(op)

    def complete(self, task: str, builder: str, fence: int, artifact: str | Path, recipient_receipt_sha: str):
        if not SHA_RE.fullmatch(recipient_receipt_sha):
            raise GateError("recipient proof SHA needed before DONE_VERIFIED")
        digest = sha256_file(artifact)
        def op():
            row = self._task(task)
            self._owns(row, builder, fence)
            if digest != row["checkpoint_sha"]:
                raise GateError("completion artifact differs from checked-in checkpoint")
            self.db.execute("UPDATE tasks SET state='DONE_VERIFIED',active_builder=NULL,lease_until=NULL,epoch=?,updated=? WHERE task_id=?",
                            (fence + 1, self.clock(), task))
            self._journal(task, "complete_verified", {"builder": builder, "fence": fence, "artifact_sha": digest, "recipient_receipt_sha": recipient_receipt_sha})
            return {"state": "DONE_VERIFIED", "sha256": digest}
        return self._transaction(op)

    def status(self, task: str):
        return dict(self._task(task))

    def verify_journal(self):
        prev = "0" * 64
        rows = self.db.execute("SELECT * FROM journal ORDER BY seq").fetchall()
        for r in rows:
            if r["prev_hash"] != prev:
                raise GateError(f"journal parent hash mismatch at seq {r['seq']}")
            data = canonical({"task_id": r["task_id"], "kind": r["kind"], "payload": json.loads(r["payload"]), "created": r["created"]})
            expected = hashlib.sha256((prev + data).encode("utf-8")).hexdigest()
            if expected != r["entry_hash"]:
                raise GateError(f"journal content mismatch at seq {r['seq']}")
            prev = expected
        return {"entries": len(rows), "last_sha256": prev, "chain": "PASS"}


def main(argv=None):
    p = argparse.ArgumentParser(description="V101 option2 guarded failover candidate. No providers run here.")
    p.add_argument("--db", required=True, help="Isolated local state path. Do not use LIVE DB without Codex integration")
    sub = p.add_subparsers(dest="command", required=True)
    reg = sub.add_parser("register");reg.add_argument("builder");reg.add_argument("adapter");reg.add_argument("cost_mode", choices=sorted(COST_MODES));reg.add_argument("--evidence-sha", default="")
    create = sub.add_parser("create");create.add_argument("task")
    start = sub.add_parser("start");start.add_argument("task");start.add_argument("builder")
    cp = sub.add_parser("checkpoint");cp.add_argument("task");cp.add_argument("builder");cp.add_argument("fence", type=int);cp.add_argument("path")
    expire = sub.add_parser("expire");expire.add_argument("task")
    fail = sub.add_parser("fail");fail.add_argument("task");fail.add_argument("builder");fail.add_argument("fence", type=int);fail.add_argument("signal", choices=sorted(SIGNALS))
    st = sub.add_parser("status");st.add_argument("task")
    sub.add_parser("verify")
    args = p.parse_args(argv)
    gov = Governor(args.db)
    try:
        if args.command == "register": res = gov.register(args.builder, args.adapter, args.cost_mode, verified=bool(args.evidence_sha), evidence_sha=args.evidence_sha)
        elif args.command == "create": res = gov.create_task(args.task)
        elif args.command == "start": res = gov.start(args.task, args.builder)
        elif args.command == "checkpoint": res = gov.checkpoint(args.task,args.builder,args.fence,args.path)
        elif args.command == "fail": res = gov.fail(args.task,args.builder,args.fence,args.signal)
        elif args.command == "expire": res = gov.expire(args.task)
        elif args.command == "status": res = gov.status(args.task)
        elif args.command == "verify": res = gov.verify_journal()
        else: raise GateError("unknown subcommand")
        print(canonical({"ok":True,"result":res}))
    except (GateError, ValueError, sqlite3.Error, OSError) as exc:
        print(canonical({"ok":False,"error":str(exc)}))
        return 2
    finally:
        gov.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
