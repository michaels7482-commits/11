"""Dani-Din continuity: canonical projects and evidence-backed commitments.

Reminders are durable local inbox records. This module never sends messages,
approves a Human Gate, or declares a commitment fulfilled from model prose.
"""
from __future__ import annotations

import hashlib
import json
import math

from .policy import PolicyError, safe_path
from .storage import canonical_json, now, uid


SCHEMA = """
CREATE TABLE IF NOT EXISTS projects(
 id TEXT PRIMARY KEY, title TEXT NOT NULL, owner TEXT NOT NULL,
 current_goal TEXT NOT NULL, phase TEXT NOT NULL,
 queue_json TEXT NOT NULL DEFAULT '[]', blockers_json TEXT NOT NULL DEFAULT '[]',
 gates_json TEXT NOT NULL DEFAULT '[]', last_receipt_id TEXT REFERENCES receipts(id),
 next_safe_action TEXT NOT NULL, source_refs_json TEXT NOT NULL DEFAULT '[]',
 version INTEGER NOT NULL DEFAULT 1, created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS commitments(
 id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
 title TEXT NOT NULL, owner TEXT NOT NULL, due_at REAL NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('OPEN','ACTIVE','BLOCKED','OVERDUE','FULFILLED','CANCELLED')),
 evidence_ids_json TEXT NOT NULL DEFAULT '[]', fulfillment_receipt_id TEXT REFERENCES receipts(id),
 reminder_policy_json TEXT NOT NULL, last_reminded_at REAL, next_reminder_at REAL,
 version INTEGER NOT NULL DEFAULT 1, created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS commitments_due ON commitments(state,due_at,next_reminder_at);
CREATE TABLE IF NOT EXISTS commitment_reminders(
 id TEXT PRIMARY KEY, commitment_id TEXT NOT NULL REFERENCES commitments(id),
 scheduled_for REAL NOT NULL, action TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('PENDING','READY','ACKNOWLEDGED')),
 evidence_id TEXT REFERENCES evidence(id), created_at REAL NOT NULL,
 UNIQUE(commitment_id,scheduled_for)
);
"""


class DaniDinManager:
    TRANSITIONS = {
        "OPEN": {"ACTIVE", "BLOCKED", "OVERDUE", "FULFILLED", "CANCELLED"},
        "ACTIVE": {"BLOCKED", "OVERDUE", "FULFILLED", "CANCELLED"},
        "BLOCKED": {"ACTIVE", "OVERDUE", "FULFILLED", "CANCELLED"},
        "OVERDUE": {"ACTIVE", "BLOCKED", "FULFILLED", "CANCELLED"},
        "FULFILLED": set(), "CANCELLED": set(),
    }
    DEFAULT_REMINDER_POLICY = {"enabled": True, "interval_seconds": 3600, "action": "owner_inbox"}

    def __init__(self, store):
        self.store = store
        with store.connect() as connection:
            connection.executescript(SCHEMA)

    @staticmethod
    def _audit(connection, kind, payload, trace_id=""):
        # Import at invocation to keep migration schema imports independent.
        from .governance import audit
        return audit(connection, kind, payload, trace_id)

    @staticmethod
    def _text(value, name, maximum=10_000, *, empty=False):
        if not isinstance(value, str) or "\x00" in value:
            raise ValueError(name + " must be text")
        value = value.strip()
        if len(value) > maximum or (not empty and not value):
            raise ValueError("Invalid " + name)
        return value

    @staticmethod
    def _time(value, name="time"):
        if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value) or value < 0:
            raise ValueError(name + " must be a finite UTC epoch timestamp")
        return float(value)

    @staticmethod
    def _array(value, name):
        if not isinstance(value, list) or len(value) > 500:
            raise ValueError(name + " must be a bounded list")
        serialized = canonical_json(value)
        if len(serialized.encode()) > 100_000:
            raise ValueError(name + " exceeds the size limit")
        return serialized

    @classmethod
    def _reminder_policy(cls, policy):
        if policy is None:
            return dict(cls.DEFAULT_REMINDER_POLICY)
        if not isinstance(policy, dict) or set(policy) - set(cls.DEFAULT_REMINDER_POLICY):
            raise ValueError("Unknown reminder policy fields")
        merged = {**cls.DEFAULT_REMINDER_POLICY, **policy}
        interval = merged["interval_seconds"]
        if (type(merged["enabled"]) is not bool or merged["action"] != "owner_inbox" or
                isinstance(interval, bool) or not isinstance(interval, (float, int)) or not math.isfinite(interval) or not 60 <= interval <= 31_536_000):
            raise ValueError("Only bounded local owner-inbox reminders are supported")
        return merged

    def create_project(self, title, current_goal="", owner="owner", phase="PLANNING", source_refs=None):
        timestamp = now()
        record = dict(id=uid(), title=self._text(title, "title", 300), owner=self._text(owner, "owner", 200),
                      current_goal=self._text(current_goal, "current_goal", empty=True), phase=self._text(phase, "phase", 100),
                      queue_json="[]", blockers_json="[]", gates_json="[]", last_receipt_id=None,
                      next_safe_action="Review the current goal and choose an authorized local task.",
                      source_refs_json=self._array([] if source_refs is None else source_refs, "source_refs"), version=1,
                      created_at=timestamp, updated_at=timestamp)
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("INSERT INTO projects(id,title,owner,current_goal,phase,queue_json,blockers_json,gates_json,last_receipt_id,next_safe_action,source_refs_json,version,created_at,updated_at) "
                               "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", tuple(record.values()))
            self._audit(connection, "HILA_PROJECT_CREATED", {"project_id": record["id"], "owner": record["owner"]}, record["id"])
        return self.state(record["id"])

    def list_projects(self):
        return [self.state(row["id"]) for row in self.store.all("SELECT id FROM projects ORDER BY updated_at DESC,id LIMIT 500")]

    def update_project(self, project_id, *, current_goal=None, phase=None, open_queue=None, blockers=None,
                       human_gates=None, next_safe_action=None, source_refs=None, last_receipt_id=None, expected_version=None):
        values = {}
        for key, value in (("current_goal", current_goal), ("phase", phase), ("next_safe_action", next_safe_action)):
            if value is not None:
                values[key] = self._text(value, key, 100 if key == "phase" else 10_000, empty=key == "current_goal")
        for key, value in (("queue_json", open_queue), ("blockers_json", blockers), ("gates_json", human_gates), ("source_refs_json", source_refs)):
            if value is not None:
                values[key] = self._array(value, key)
        if last_receipt_id is not None:
            self._verified_receipt(last_receipt_id)
            values["last_receipt_id"] = last_receipt_id
        if not values:
            return self.state(project_id)
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            record = connection.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
            if record is None:
                raise KeyError(project_id)
            if expected_version is not None and record["version"] != expected_version:
                raise PolicyError("Canonical project state changed; refresh before updating")
            assignments = ",".join(key + "=?" for key in values)
            connection.execute(f"UPDATE projects SET {assignments},version=version+1,updated_at=? WHERE id=?",
                               (*values.values(), now(), project_id))
            self._audit(connection, "HILA_PROJECT_UPDATED", {"project_id": project_id, "fields": sorted(values)}, project_id)
        return self.state(project_id)

    def state(self, project_id):
        row = self.store.one("SELECT * FROM projects WHERE id=?", (project_id,))
        if row is None:
            raise KeyError(project_id)
        commitments = self.list_commitments(project_id)
        receipt, receipt_error = None, None
        if row["last_receipt_id"]:
            try:
                receipt = self._verified_receipt(row["last_receipt_id"])
            except (PolicyError, KeyError, ValueError) as exc:
                receipt_error = str(exc)
        return {
            "id": row["id"], "title": row["title"], "owner": row["owner"], "current_goal": row["current_goal"],
            "phase": row["phase"], "open_queue": json.loads(row["queue_json"]), "blockers": json.loads(row["blockers_json"]),
            "human_gates": json.loads(row["gates_json"]), "commitments": commitments,
            "last_verified_receipt": receipt, "last_receipt_error": receipt_error,
            "next_safe_action": "Recheck the saved receipt and its evidence before continuing." if receipt_error else row["next_safe_action"],
            "source_of_truth_refs": json.loads(row["source_refs_json"]), "version": row["version"],
            "created_at": row["created_at"], "updated_at": row["updated_at"],
            "reminders": self.store.all("SELECT r.* FROM commitment_reminders r JOIN commitments c ON c.id=r.commitment_id "
                                         "WHERE c.project_id=? AND r.status!='ACKNOWLEDGED' ORDER BY r.created_at DESC LIMIT 100", (project_id,)),
        }

    def create_commitment(self, project_id, title, owner="owner", due_at=None, reminder_policy=None):
        if not self.store.one("SELECT id FROM projects WHERE id=?", (project_id,)):
            raise KeyError(project_id)
        due = self._time(due_at, "due_at")
        policy = self._reminder_policy(reminder_policy)
        timestamp = now()
        record = dict(id=uid(), project_id=project_id, title=self._text(title, "title", 1000), owner=self._text(owner, "owner", 200),
                      due_at=due, state="OPEN", evidence_ids_json="[]", fulfillment_receipt_id=None,
                      reminder_policy_json=canonical_json(policy), last_reminded_at=None,
                      next_reminder_at=due if policy["enabled"] else None, version=1,
                      created_at=timestamp, updated_at=timestamp)
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("INSERT INTO commitments(id,project_id,title,owner,due_at,state,evidence_ids_json,fulfillment_receipt_id,reminder_policy_json,last_reminded_at,next_reminder_at,version,created_at,updated_at) "
                               "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", tuple(record.values()))
            self._audit(connection, "HILA_COMMITMENT_CREATED", {"commitment_id": record["id"], "project_id": project_id, "due_at": due}, project_id)
        return self.get_commitment(record["id"])

    def get_commitment(self, commitment_id):
        row = self.store.one("SELECT * FROM commitments WHERE id=?", (commitment_id,))
        if row is None:
            raise KeyError(commitment_id)
        return {**{key: value for key, value in row.items() if not key.endswith("_json")},
                "evidence_ids": json.loads(row["evidence_ids_json"]), "reminder_policy": json.loads(row["reminder_policy_json"])}

    def list_commitments(self, project_id=None):
        if project_id is None:
            rows = self.store.all("SELECT id FROM commitments ORDER BY due_at,id LIMIT 1000")
        else:
            rows = self.store.all("SELECT id FROM commitments WHERE project_id=? ORDER BY due_at,id LIMIT 1000", (project_id,))
        return [self.get_commitment(row["id"]) for row in rows]

    def _evidence(self, identities):
        if not isinstance(identities, list) or not 1 <= len(identities) <= 100 or any(not isinstance(item, str) for item in identities):
            raise PolicyError("Intact evidence references are required")
        verified = []
        for identity in dict.fromkeys(identities):
            evidence = self.store.one("SELECT * FROM evidence WHERE id=?", (identity,))
            if evidence is None:
                raise PolicyError("Referenced evidence is missing")
            try:
                path = safe_path(self.store.settings.evidence_dir, evidence["path"])
                if not path.is_file() or path.stat().st_size > 20_000_000:
                    raise PolicyError("Referenced evidence is invalid")
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
            except OSError as exc:
                raise PolicyError("Referenced evidence is unavailable") from exc
            if digest != evidence["sha256"]:
                raise PolicyError("Referenced evidence integrity check failed")
            verified.append(identity)
        return verified

    def _verified_receipt(self, receipt_id, *, subject=None):
        tables = self.store.one("SELECT name FROM sqlite_master WHERE type='table' AND name='receipts'")
        if not tables:
            raise PolicyError("Machine receipt system is unavailable; fulfillment is blocked")
        receipt = self.store.one("SELECT * FROM receipts WHERE id=?", (receipt_id,))
        if not receipt or receipt["status"] != "VERIFIED":
            raise PolicyError("A VERIFIED machine receipt is required")
        if subject is not None and receipt["subject"] != subject:
            raise PolicyError("Receipt belongs to a different commitment")
        evidence_ids = self._evidence(json.loads(receipt["evidence_ids_json"]))
        return {**{key: value for key, value in receipt.items() if not key.endswith("_json")},
                "payload": json.loads(receipt["payload_json"]), "evidence_ids": evidence_ids, "integrity_ok": True}

    def transition_commitment(self, commitment_id, state, evidence_ids=None, receipt_id=None, reason=""):
        if state not in self.TRANSITIONS:
            raise ValueError("Unknown commitment state")
        reason = self._text(reason, "reason", 2000, empty=True)
        verified_evidence = None
        if state == "FULFILLED":
            if not receipt_id:
                raise PolicyError("Fulfillment requires a VERIFIED machine receipt and intact evidence")
            receipt = self._verified_receipt(receipt_id, subject=commitment_id)
            verified_evidence = self._evidence(evidence_ids if evidence_ids is not None else receipt["evidence_ids"])
            if not set(verified_evidence).issubset(receipt["evidence_ids"]):
                raise PolicyError("Fulfillment evidence must be included in the verified receipt")
        elif evidence_ids is not None or receipt_id is not None:
            raise ValueError("Fulfillment evidence is accepted only when fulfilling a commitment")
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT * FROM commitments WHERE id=?", (commitment_id,)).fetchone()
            if row is None:
                raise KeyError(commitment_id)
            if state not in self.TRANSITIONS[row["state"]]:
                raise ValueError("Illegal commitment transition " + row["state"] + " -> " + state)
            if state == "OVERDUE" and row["due_at"] >= now():
                raise ValueError("A commitment cannot become overdue before its due time")
            connection.execute("UPDATE commitments SET state=?,evidence_ids_json=?,fulfillment_receipt_id=?,version=version+1,updated_at=?,"
                               "next_reminder_at=CASE WHEN ? IN ('FULFILLED','CANCELLED') THEN NULL ELSE next_reminder_at END WHERE id=?",
                               (state, canonical_json(verified_evidence or []), receipt_id, now(), state, commitment_id))
            if state in {"FULFILLED", "CANCELLED"}:
                connection.execute("UPDATE commitment_reminders SET status='ACKNOWLEDGED' WHERE commitment_id=?", (commitment_id,))
            if state == "FULFILLED":
                connection.execute("UPDATE projects SET last_receipt_id=?,version=version+1,updated_at=? WHERE id=?", (receipt_id, now(), row["project_id"]))
            if state in {"FULFILLED", "CANCELLED"}:
                still_overdue = connection.execute("SELECT 1 FROM commitments WHERE project_id=? AND state NOT IN ('FULFILLED','CANCELLED') "
                                                   "AND due_at<? LIMIT 1", (row["project_id"], now())).fetchone()
                if not still_overdue:
                    connection.execute("UPDATE projects SET next_safe_action=?,version=version+1,updated_at=? WHERE id=?",
                                       ("Review the latest evidence and choose an authorized local task.", now(), row["project_id"]))
            self._audit(connection, "HILA_COMMITMENT_TRANSITION", {"commitment_id": commitment_id, "from": row["state"],
                                                                 "to": state, "reason": reason, "receipt_id": receipt_id}, row["project_id"])
        return self.get_commitment(commitment_id)

    def _finish_reminder(self, reminder_id):
        with self.store.lock:
            row = self.store.one("SELECT r.*,c.project_id,c.owner,c.title,c.due_at,c.state AS commitment_state FROM commitment_reminders r "
                                 "JOIN commitments c ON c.id=r.commitment_id WHERE r.id=?", (reminder_id,))
            if row is None or row["status"] != "PENDING":
                return row
            if row["commitment_state"] in {"FULFILLED", "CANCELLED"}:
                self.store.execute("UPDATE commitment_reminders SET status='ACKNOWLEDGED' WHERE id=?", (reminder_id,))
                return self.store.one("SELECT * FROM commitment_reminders WHERE id=?", (reminder_id,))
            observed = {key: row[key] for key in ("id", "commitment_id", "project_id", "owner", "title", "due_at", "scheduled_for", "action")}
            observed["next_safe_action"] = "Review the overdue commitment. Verify its outcome or explicitly choose a new due time."
            evidence = self.store.put_evidence(canonical_json(observed).encode(), "hila.reminder", row["commitment_id"],
                                                {"reminder_id": reminder_id}, suffix=".json")
            with self.store.connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                changed = connection.execute("UPDATE commitment_reminders SET status='READY',evidence_id=? WHERE id=? AND status='PENDING'",
                                             (evidence["id"], reminder_id)).rowcount
                if changed:
                    self._audit(connection, "HILA_LOCAL_REMINDER", {"reminder_id": reminder_id, "commitment_id": row["commitment_id"],
                                                                  "evidence_id": evidence["id"], "external_message_sent": False}, row["project_id"])
            return self.store.one("SELECT * FROM commitment_reminders WHERE id=?", (reminder_id,))

    def detect_overdue(self, now_at=None, limit=100):
        timestamp = self._time(now() if now_at is None else now_at)
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("Overdue scan limit must be 1..500")
        overdue_ids, created_reminders, transitions = [], [], []
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            rows = connection.execute("SELECT * FROM commitments WHERE state NOT IN ('FULFILLED','CANCELLED') AND due_at<? "
                                      "ORDER BY due_at,id LIMIT ?", (timestamp, limit)).fetchall()
            for row in rows:
                overdue_ids.append(row["id"])
                state_changed = row["state"] != "OVERDUE"
                if state_changed:
                    connection.execute("UPDATE commitments SET state='OVERDUE',version=version+1,updated_at=? WHERE id=?", (timestamp, row["id"]))
                    transitions.append((row["id"], row["project_id"], row["state"]))
                    self._audit(connection, "HILA_COMMITMENT_OVERDUE", {"commitment_id": row["id"], "previous_state": row["state"],
                                                                      "observed_at": timestamp}, row["project_id"])
                policy = self._reminder_policy(json.loads(row["reminder_policy_json"]))
                reminder_changed = False
                if policy["enabled"] and (row["next_reminder_at"] is None or row["next_reminder_at"] <= timestamp):
                    scheduled = row["next_reminder_at"] if row["next_reminder_at"] is not None else row["due_at"]
                    identity = uid()
                    inserted = connection.execute("INSERT OR IGNORE INTO commitment_reminders(id,commitment_id,scheduled_for,action,status,created_at) VALUES(?,?,?,?,?,?)",
                                                  (identity, row["id"], scheduled, "owner_inbox", "PENDING", timestamp))
                    if inserted.rowcount:
                        created_reminders.append(identity)
                        reminder_changed = True
                    connection.execute("UPDATE commitments SET last_reminded_at=?,next_reminder_at=? WHERE id=?",
                                       (timestamp, timestamp + policy["interval_seconds"], row["id"]))
                if state_changed or reminder_changed:
                    connection.execute("UPDATE projects SET next_safe_action=?,version=version+1,updated_at=? WHERE id=?",
                                       ("Review overdue commitments and their local reminders before choosing the next task.", timestamp, row["project_id"]))
        reminders = [self._finish_reminder(identity) for identity in created_reminders]
        # A crash after allocation retains PENDING reminders; complete them safely.
        pending = self.store.all("SELECT id FROM commitment_reminders WHERE status='PENDING' ORDER BY created_at LIMIT ?", (limit,))
        for row in pending:
            if row["id"] not in created_reminders:
                reminders.append(self._finish_reminder(row["id"]))
        return {"checked_at": timestamp, "overdue_ids": overdue_ids, "newly_overdue": len(transitions),
                "reminders": reminders, "external_messages_sent": 0, "bounded_limit": limit}

    def reschedule_commitment(self, commitment_id, due_at, reason=""):
        due = self._time(due_at, "due_at")
        reason = self._text(reason, "reason", 2000, empty=True)
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT * FROM commitments WHERE id=?", (commitment_id,)).fetchone()
            if row is None:
                raise KeyError(commitment_id)
            if row["state"] in {"FULFILLED", "CANCELLED"}:
                raise ValueError("Terminal commitments cannot be rescheduled")
            policy = self._reminder_policy(json.loads(row["reminder_policy_json"]))
            connection.execute("UPDATE commitments SET due_at=?,state='OPEN',last_reminded_at=NULL,next_reminder_at=?,version=version+1,updated_at=? WHERE id=?",
                               (due, due if policy["enabled"] else None, now(), commitment_id))
            connection.execute("UPDATE commitment_reminders SET status='ACKNOWLEDGED' WHERE commitment_id=?", (commitment_id,))
            self._audit(connection, "HILA_COMMITMENT_RESCHEDULED", {"commitment_id": commitment_id, "due_at": due, "reason": reason}, row["project_id"])
        return self.get_commitment(commitment_id)

    def reconcile(self, now_at=None):
        report = self.detect_overdue(now_at=now_at)
        report["projects"] = self.store.one("SELECT count(*) AS n FROM projects")["n"]
        report["commitments"] = self.store.one("SELECT count(*) AS n FROM commitments")["n"]
        self.store.event("HILA_RECONCILED", {key: report[key] for key in ("checked_at", "newly_overdue", "projects", "commitments")})
        return report

    reconcile_boot = reconcile
