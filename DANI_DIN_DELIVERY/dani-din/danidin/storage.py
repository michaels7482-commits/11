from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager


def now(): return time.time()
def uid(): return uuid.uuid4().hex
def canonical_json(obj): return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_versions(version INTEGER PRIMARY KEY, applied_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS missions(id TEXT PRIMARY KEY, title TEXT NOT NULL, outcome TEXT NOT NULL,
 status TEXT NOT NULL, priority INTEGER NOT NULL, next_action TEXT, next_check_at REAL,
 source_ids_json TEXT NOT NULL, created_at REAL NOT NULL, updated_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, mission_id TEXT NOT NULL REFERENCES missions(id),
 source_id TEXT NOT NULL REFERENCES sources(id), scout TEXT NOT NULL, status TEXT NOT NULL,
 attempts INTEGER NOT NULL DEFAULT 0, max_attempts INTEGER NOT NULL, available_at REAL NOT NULL,
 locked_until REAL, lease_id TEXT, last_error TEXT, created_at REAL NOT NULL, finished_at REAL,
 UNIQUE(mission_id,source_id,scout));
CREATE INDEX IF NOT EXISTS jobs_ready ON jobs(status,available_at);
CREATE TABLE IF NOT EXISTS schedules(id TEXT PRIMARY KEY, title TEXT, outcome TEXT, source_ids_json TEXT,
 interval_seconds REAL, next_run_at REAL, enabled INTEGER, created_at REAL);
CREATE TABLE IF NOT EXISTS source_refresh_state(source_id TEXT PRIMARY KEY REFERENCES sources(id), next_run_at REAL NOT NULL, mission_id TEXT);
CREATE TABLE IF NOT EXISTS leases(id TEXT PRIMARY KEY, subject TEXT NOT NULL, capabilities_json TEXT NOT NULL,
 scope_json TEXT NOT NULL, issued_at REAL NOT NULL, expires_at REAL NOT NULL, revoked_at REAL, signature TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sources(id TEXT PRIMARY KEY, url TEXT UNIQUE NOT NULL, domain TEXT,
 allowed INTEGER NOT NULL, license TEXT, terms_checked_at REAL, refresh_interval REAL, last_fetch_at REAL);
CREATE TABLE IF NOT EXISTS findings(id TEXT PRIMARY KEY, source_id TEXT REFERENCES sources(id),
 mission_id TEXT REFERENCES missions(id), scout TEXT, title TEXT, summary TEXT, raw_hash TEXT,
 observed_at REAL, evidence_id TEXT, score REAL, reasons_json TEXT, UNIQUE(source_id,raw_hash));
CREATE TABLE IF NOT EXISTS mission_findings(mission_id TEXT REFERENCES missions(id), finding_id TEXT REFERENCES findings(id),
 PRIMARY KEY(mission_id,finding_id));
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT, trace_id TEXT, type TEXT NOT NULL,
 payload_json TEXT NOT NULL, created_at REAL NOT NULL, prev_hash TEXT NOT NULL, hash TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS events_no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT,'append-only events'); END;
CREATE TRIGGER IF NOT EXISTS events_no_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT,'append-only events'); END;
CREATE TABLE IF NOT EXISTS evidence(id TEXT PRIMARY KEY, trace_id TEXT, kind TEXT, path TEXT UNIQUE,
 sha256 TEXT, metadata_json TEXT, created_at REAL);
CREATE TRIGGER IF NOT EXISTS evidence_no_update BEFORE UPDATE ON evidence BEGIN SELECT RAISE(ABORT,'append-only evidence'); END;
CREATE TRIGGER IF NOT EXISTS evidence_no_delete BEFORE DELETE ON evidence BEGIN SELECT RAISE(ABORT,'append-only evidence'); END;
CREATE TABLE IF NOT EXISTS approvals(id TEXT PRIMARY KEY, action_type TEXT, preview_json TEXT,
 status TEXT NOT NULL, created_at REAL, decided_at REAL, expires_at REAL);
CREATE TABLE IF NOT EXISTS memories(id TEXT PRIMARY KEY, kind TEXT, content TEXT, provenance TEXT,
 confidence REAL, expires_at REAL, created_at REAL, embedding_json TEXT, embedding_model TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts USING fts5(content, memory_id UNINDEXED);
CREATE TABLE IF NOT EXISTS relations(id TEXT PRIMARY KEY, subject TEXT, predicate TEXT, object TEXT,
 provenance TEXT, created_at REAL);
CREATE TABLE IF NOT EXISTS council_runs(id TEXT PRIMARY KEY, question TEXT, result_json TEXT, created_at REAL);
CREATE TABLE IF NOT EXISTS lessons(id TEXT PRIMARY KEY, trigger TEXT, result TEXT, cause TEXT, fix TEXT,
 prevention TEXT, evidence_id TEXT, created_at REAL);
CREATE TABLE IF NOT EXISTS inventions(id TEXT PRIMARY KEY, title TEXT, problem TEXT, mechanism TEXT,
 novelty_hypothesis TEXT, prior_art_status TEXT, hash TEXT, created_at REAL);
CREATE TABLE IF NOT EXISTS disclosures(id TEXT PRIMARY KEY, invention_id TEXT, destination TEXT,
 summary TEXT, approved INTEGER, created_at REAL);
"""


class Store:
    def __init__(self, settings, *, migration_lock_held=False):
        self.settings = settings
        fresh = not settings.db_path.exists()
        settings.ensure()
        self.lock = threading.RLock()
        with self.connect() as conn:
            conn.executescript(SCHEMA)
            conn.execute("INSERT OR IGNORE INTO schema_versions VALUES (1,?)", (now(),))
            version = conn.execute("SELECT max(version) FROM schema_versions").fetchone()[0]
            if version not in {1,101}: raise RuntimeError("Unsupported database schema version")
        from .migrations import migrate
        migrate(self,fresh=fresh,lock_held=migration_lock_held)
        if os.name != "nt": settings.db_path.chmod(0o600)

    def ensure_schema(self, lock_held=False):
        from .migrations import migrate
        migrate(self,lock_held=lock_held)

    @contextmanager
    def connect(self):
        with self.lock:
            conn = sqlite3.connect(self.settings.db_path, timeout=20)
            try:
                # SQLite PRAGMAs can fail before the context yields (for example,
                # a corrupt DB on Windows). Always close that handle so the
                # forensic recovery path can rename/remove the broken file.
                conn.row_factory = sqlite3.Row
                conn.execute("PRAGMA foreign_keys=ON")
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("PRAGMA busy_timeout=20000")
                try:
                    yield conn
                    conn.commit()
                except BaseException:
                    conn.rollback()
                    raise
            finally:
                conn.close()

    def all(self, sql, args=()):
        with self.connect() as c: return [dict(r) for r in c.execute(sql, args).fetchall()]
    def one(self, sql, args=()):
        with self.connect() as c:
            r = c.execute(sql, args).fetchone()
            return dict(r) if r else None
    def execute(self, sql, args=()):
        with self.connect() as c: return c.execute(sql, args).rowcount

    def event(self, kind, payload, trace_id=""):
        from .secrets import redact
        payload = getattr(self,'redactor',redact)(payload)
        serialized = canonical_json(payload)
        if len(serialized) > 200_000: raise ValueError("Audit payload too large")
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            prev = c.execute("SELECT hash FROM events ORDER BY id DESC LIMIT 1").fetchone()
            previous = prev[0] if prev else "0" * 64
            record = dict(trace_id=trace_id, type=kind, payload_json=serialized, created_at=now(), prev_hash=previous)
            record["hash"] = hashlib.sha256(canonical_json(record).encode()).hexdigest()
            cur = c.execute("INSERT INTO events(trace_id,type,payload_json,created_at,prev_hash,hash) VALUES(?,?,?,?,?,?)",
                            tuple(record[k] for k in ("trace_id","type","payload_json","created_at","prev_hash","hash")))
            record["id"] = cur.lastrowid
        return record

    def verify_events(self):
        previous, errors, count = "0" * 64, [], 0
        for row in self.all("SELECT * FROM events ORDER BY id"):
            body = {k: row[k] for k in ("trace_id", "type", "payload_json", "created_at", "prev_hash")}
            digest = hashlib.sha256(canonical_json(body).encode()).hexdigest()
            if row["prev_hash"] != previous or row["hash"] != digest: errors.append(row["id"])
            previous, count = row["hash"], count + 1
        # The canonical audit table mirrors every immutable event, including old history.
        if self.one("SELECT name FROM sqlite_master WHERE type='table' AND name='audit_events'"):
            mismatches=self.all("SELECT e.id FROM events e LEFT JOIN audit_events a ON a.event_id=e.id WHERE a.event_id IS NULL OR a.event_hash!=e.hash OR a.sequence!=e.id UNION SELECT a.event_id FROM audit_events a LEFT JOIN events e ON e.id=a.event_id WHERE e.id IS NULL")
            errors += [r[next(iter(r))] for r in mismatches]
        return dict(ok=not errors, count=count, errors=errors, head=previous)

    def put_evidence(self, data, kind, trace_id, metadata=None, suffix=".txt"):
        if not isinstance(data, bytes): raise TypeError("Evidence must be bytes")
        if len(data) > 20_000_000: raise ValueError("Evidence exceeds 20MB limit")
        if suffix not in {".txt", ".html", ".json", ".png", ".zip", ".bin", ".md"}:
            raise ValueError("Unsupported evidence suffix")
        identity = uid()
        rel = identity + suffix
        path = self.settings.evidence_dir / rel
        record = dict(id=identity,trace_id=trace_id,kind=kind,path=rel,
                      sha256=hashlib.sha256(data).hexdigest(),metadata_json=canonical_json(metadata or {}),created_at=now())
        with self.lock:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                with os.fdopen(fd, "wb") as out:
                    out.write(data); out.flush(); os.fsync(out.fileno())
                with self.connect() as c:
                    c.execute("INSERT INTO evidence VALUES(?,?,?,?,?,?,?)", tuple(record.values()))
            except BaseException:
                path.unlink(missing_ok=True)
                raise
        return record

    def verify_evidence(self):
        from .policy import safe_path
        errors, count = [], 0
        for row in self.all("SELECT * FROM evidence"):
            try:
                path = safe_path(self.settings.evidence_dir,row["path"])
                valid = path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"]
            except (ValueError,OSError): valid = False
            if not valid: errors.append(row["id"])
            count += 1
        return dict(ok=not errors,count=count,errors=errors)
