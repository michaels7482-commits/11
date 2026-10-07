"""Configured company roles over the existing mission, job and evidence records.

Roles describe responsibility, not live AI workers or tool authority. Profiles
never issue leases, permissions, paid calls, messages or source-code changes.
"""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import json
import os
import threading

from .governance import audit, redacted
from .policy import PolicyError, safe_path
from .storage import canonical_json, now, uid


CAPABILITIES = frozenset({"evidence.read", "research.assess", "source.collect", "work.coordinate", "lesson.record"})
PROFILES = {
    "scout": {"name_he": "גשש מחקר", "capabilities": {"evidence.read", "research.assess"}},
    "spider": {"name_he": "איסוף ממקורות מורשים", "capabilities": {"evidence.read", "research.assess", "source.collect"}},
    "octopus": {"name_he": "תיאום משימות מוגבל", "capabilities": CAPABILITIES},
}
CATALOG = (
    ("operations", "תפעול", "אופק", "תהליכים, תיאום ומשימות שוטפות"),
    ("finance", "כספים", "מאיה", "מחקר פיננסי, תקציב ותיעוד; ללא תשלומים אוטומטיים"),
    ("legal", "משפט וציות", "תמר", "ארגון ראיות ושאלות לבדיקה משפטית אנושית"),
    ("security", "אבטחה", "ארז", "בדיקת הרשאות, ראיות וסיכונים"),
    ("engineering", "הנדסה", "איתי", "מיפוי דרישות ועבודת פיתוח מאושרת"),
    ("qa", "איכות ובדיקות", "יעל", "קריטריוני קבלה ואימות תוצאות בפועל"),
    ("research", "מחקר", "נועם", "איסוף מידע מורשה ובדיקת מקורות"),
    ("customers", "לקוחות", "שירה", "ארגון פניות ומשוב; ללא שליחת הודעות אוטומטית"),
    ("people", "אנשים", "רוני", "תכנון תפקידים, אחריות וצרכי צוות"),
    ("marketing", "שיווק", "ליאור", "מחקר מסרים וקמפיינים; פרסום דורש אישור"),
    ("data", "נתונים", "אלון", "איכות נתונים, מקוריות ומדידה"),
    ("board", "דירקטוריון וממשל תאגידי", "מיכל", "מעקב החלטות, סיכונים וחומרי דיווח לבדיקה אנושית"),
)
SCHEMA = """
CREATE TABLE IF NOT EXISTS enterprise_roles(
 id TEXT PRIMARY KEY, department_id TEXT UNIQUE NOT NULL,
 profile_json TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision>0),
 created_at REAL NOT NULL, updated_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS enterprise_assignments(
 id TEXT PRIMARY KEY, idempotency_key TEXT UNIQUE NOT NULL, fingerprint TEXT NOT NULL,
 department_id TEXT NOT NULL, role_id TEXT NOT NULL REFERENCES enterprise_roles(id),
 project_id TEXT REFERENCES projects(id), mission_id TEXT UNIQUE REFERENCES missions(id),
 detective_id TEXT REFERENCES detectives(id), profile_json TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('RESERVED','ASSIGNED')),
 evidence_id TEXT REFERENCES evidence(id), created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS enterprise_lesson_links(
 lesson_id TEXT PRIMARY KEY REFERENCES lessons(id), assignment_id TEXT NOT NULL REFERENCES enterprise_assignments(id),
 idempotency_key TEXT UNIQUE NOT NULL, fingerprint TEXT NOT NULL, evidence_ids_json TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS enterprise_lessons_no_update BEFORE UPDATE ON enterprise_lesson_links
 BEGIN SELECT RAISE(ABORT,'append-only enterprise lessons'); END;
CREATE TRIGGER IF NOT EXISTS enterprise_lessons_no_delete BEFORE DELETE ON enterprise_lesson_links
 BEGIN SELECT RAISE(ABORT,'append-only enterprise lessons'); END;
"""
_LOCKS = {}
_LOCKS_GUARD = threading.Lock()


def _text(value, name, maximum=10000):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= maximum or any(ord(c) < 32 for c in value):
        raise ValueError(f"{name} must be nonempty bounded text without control characters")
    return value.strip()


def _fingerprint(value):
    return hashlib.sha256(canonical_json(value).encode()).hexdigest()


class EnterpriseManager:
    canonical_manager = "Dani-Din"

    def __init__(self, engine):
        self.engine, self.store = engine, engine.store
        identity = str(self.store.settings.db_path)
        with _LOCKS_GUARD:
            self._lock = _LOCKS.setdefault(identity, threading.RLock())
        with self._mutation_lock():
            with self.store.connect() as connection:
                connection.executescript(SCHEMA)
                timestamp = now()
                for department_id, _, _, _ in CATALOG:
                    connection.execute("INSERT OR IGNORE INTO enterprise_roles VALUES(?,?,?,?,?,?)",
                                       ("department:" + department_id, department_id,
                                        canonical_json(self._profile("octopus")), 1, timestamp, timestamp))

    @contextmanager
    def _mutation_lock(self):
        """Serialize multi-table coordination across Store instances and processes."""
        with self._lock:
            with open(self.store.settings.data_dir / "enterprise-manager.lock", "a+b") as stream:
                if os.name == "nt":
                    import msvcrt
                    stream.seek(0)
                    if not stream.read(1):
                        stream.write(b"0"); stream.flush()
                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
                else:
                    import fcntl
                    fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    if os.name == "nt":
                        stream.seek(0)
                        msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                    else:
                        fcntl.flock(stream.fileno(), fcntl.LOCK_UN)

    @staticmethod
    def _profile(profile):
        if isinstance(profile, str):
            archetype, requested = profile, None
        elif isinstance(profile, dict) and set(profile).issubset({"archetype", "capabilities"}):
            archetype, requested = profile.get("archetype"), profile.get("capabilities")
        else:
            raise ValueError("Profile requires a bounded archetype and optional capability subset")
        if not isinstance(archetype, str) or archetype not in PROFILES:
            raise ValueError("Unknown profile archetype")
        allowed = PROFILES[archetype]["capabilities"] & CAPABILITIES
        if requested is not None:
            if not isinstance(requested, list) or not requested or any(not isinstance(x, str) for x in requested):
                raise ValueError("Capabilities must be a nonempty list")
            if not set(requested).issubset(allowed):
                raise PolicyError("Profile cannot widen its original capabilities or tool authority")
            allowed = set(requested)
        return {"archetype": archetype, "name_he": PROFILES[archetype]["name_he"], "capabilities": sorted(allowed)}

    def role(self, role_id):
        row = self.store.one("SELECT * FROM enterprise_roles WHERE id=?", (role_id,))
        if not row:
            raise ValueError("Unknown configured role")
        profile = json.loads(row["profile_json"])
        return {"id": row["id"], "department_id": row["department_id"], "revision": row["revision"],
                "profile": profile, "capabilities": profile["capabilities"],
                "original_capabilities": sorted(CAPABILITIES), "canonical_manager": self.canonical_manager,
                "execution_kind": "CONFIGURED_ROLE", "grants_tool_authority": False}

    def departments(self):
        return [{"id": identity, "name_he": name, "manager_name": manager, "responsibility_he": description,
                 **{key: value for key, value in self.role("department:" + identity).items() if key != "id"},
                 "role_id": "department:" + identity}
                for identity, name, manager, description in CATALOG]

    def preflight(self, department_id, source_ids, project_id=None):
        department_id = _text(department_id, "Department", 100)
        role = self.role("department:" + department_id)
        if not isinstance(source_ids, list) or not 1 <= len(source_ids) <= 10 or any(not isinstance(s, str) for s in source_ids):
            raise ValueError("Work requires 1..10 authorized source identifiers")
        source_ids = list(dict.fromkeys(source_ids))
        for identity in source_ids:
            source = self.store.one("SELECT * FROM sources WHERE id=? AND allowed=1", (identity,))
            if not source:
                raise PolicyError("Unknown or revoked source")
            self.engine._require_source_authority(source)
        if project_id is not None:
            self.engine.manager.state(project_id)
        budget = self.store.one("SELECT * FROM budgets WHERE scope='monthly'")
        lessons = [lesson for lesson in self.lessons(department_id) if lesson["integrity_ok"]][:20]
        return {"ok": True, "canonical_manager": self.canonical_manager, "role_id": role["id"],
                "checks": [{"check": "configured_department", "passed": True},
                           {"check": "authorized_sources", "passed": True, "checked_count": len(source_ids)},
                           {"check": "project_continuity", "passed": True, "project_id": project_id}],
                "estimated_jobs": len(source_ids) * 3, "max_sources": 10, "lessons": lessons,
                "zero_spend": bool(budget and budget["zero_spend"]), "paid_calls_requested": False,
                "model_required_for_source_jobs": False, "hypothetical_scenarios_executed": False,
                "scenarios": [
                    {"id": "failure", "action": "Use existing bounded retries, checkpoints and dead letters; keep failure visible."},
                    {"id": "success", "action": "Verify executed job receipts and intact evidence before claiming completion."},
                    {"id": "update", "action": "Require intact evidence and the current role revision; retain existing authority limits."}],
                "claim_scope": "Local configuration and source authorization were checked; future scenarios are plans."}

    def _assignment(self, identity):
        row = self.store.one("SELECT * FROM enterprise_assignments WHERE id=?", (identity,))
        if not row:
            raise ValueError("Unknown work assignment")
        mission = self.store.one("SELECT * FROM missions WHERE id=?", (row["mission_id"],)) if row["mission_id"] else None
        return {key: value for key, value in row.items() if key not in {"fingerprint", "profile_json"}} | {
            "profile": json.loads(row["profile_json"]), "mission": mission,
            "mission_status": mission["status"] if mission else None,
            "canonical_manager": self.canonical_manager, "execution_kind": "CONFIGURED_ROLE",
            "grants_tool_authority": False}

    def list_assignments(self, project_id=None):
        rows = self.store.all("SELECT id FROM enterprise_assignments" + (" WHERE project_id=?" if project_id is not None else "") +
                              " ORDER BY created_at,id", (project_id,) if project_id is not None else ())
        return [self._assignment(row["id"]) for row in rows]

    def dispatch(self, title, outcome, source_ids, department_id, project_id=None, *, idempotency_key, adaptive_profile=None):
        title, outcome = _text(title, "Title", 200), _text(outcome, "Outcome")
        department_id = _text(department_id, "Department", 100)
        key = _text(idempotency_key, "Idempotency key", 300)
        plan = self.preflight(department_id, source_ids, project_id)
        profile = self._profile(adaptive_profile) if adaptive_profile is not None else None
        source_ids = list(dict.fromkeys(source_ids))
        request = {"title": title, "outcome": outcome, "source_ids": source_ids, "department_id": department_id,
                   "project_id": project_id, "adaptive_profile": profile}
        fingerprint = _fingerprint(request)
        with self._mutation_lock():
            row = self.store.one("SELECT * FROM enterprise_assignments WHERE idempotency_key=?", (key,))
            if row and row["fingerprint"] != fingerprint:
                raise PolicyError("Idempotency key was already bound to different company work")
            if row and row["status"] == "ASSIGNED":
                return {**self._assignment(row["id"]), "preflight": plan}
            if row is None:
                identity = uid()
                profile = profile or self.role(plan["role_id"])["profile"]
                with self.store.connect() as connection:
                    connection.execute("INSERT INTO enterprise_assignments VALUES(?,?,?,?,?,?,NULL,NULL,?,'RESERVED',NULL,?)",
                                       (identity, key, fingerprint, department_id, plan["role_id"], project_id,
                                        canonical_json(profile), now()))
                    audit(connection, "ENTERPRISE_ASSIGNMENT_RESERVED", {"assignment_id": identity, "department_id": department_id,
                                                                          "request_fingerprint": fingerprint}, identity)
                row = self.store.one("SELECT * FROM enterprise_assignments WHERE id=?", (identity,))
            mission = self.engine.create_mission(title, outcome, source_ids, project_id=project_id,
                                                 idempotency_key="enterprise:" + row["id"])
            detective_id = "enterprise:" + row["id"]
            department = next(item for item in CATALOG if item[0] == department_id)
            self.engine.detectives.spawn(department[2] + " / " + department[1], mission_id=mission["id"],
                                         parent_id="mission:" + mission["id"], detective_id=detective_id,
                                         max_concurrency=1, max_children=8)
            evidence = self.store.put_evidence(canonical_json({"assignment_id": row["id"], "mission_id": mission["id"],
                      "department_id": department_id, "profile": json.loads(row["profile_json"]),
                      "scope": "Configured responsibility and queued local jobs; execution is pending.",
                      "grants_tool_authority": False}).encode(), "ENTERPRISE_ASSIGNMENT", mission["id"], suffix=".json")
            with self.store.connect() as connection:
                connection.execute("UPDATE enterprise_assignments SET mission_id=?,detective_id=?,status='ASSIGNED',evidence_id=? WHERE id=? AND status='RESERVED'",
                                   (mission["id"], detective_id, evidence["id"], row["id"]))
                audit(connection, "ENTERPRISE_WORK_ASSIGNED", {"assignment_id": row["id"], "mission_id": mission["id"],
                      "department_id": department_id, "evidence_id": evidence["id"], "canonical_manager": self.canonical_manager,
                      "execution_kind": "CONFIGURED_ROLE"}, mission["id"], redactor=self.store.redactor)
            return {**self._assignment(row["id"]), "preflight": plan}

    def _evidence(self, evidence_ids):
        if not isinstance(evidence_ids, list) or not 1 <= len(evidence_ids) <= 100 or any(not isinstance(x, str) for x in evidence_ids):
            raise PolicyError("Intact evidence references are required")
        evidence_ids = list(dict.fromkeys(evidence_ids))
        rows = []
        for identity in evidence_ids:
            row = self.store.one("SELECT * FROM evidence WHERE id=?", (identity,))
            try:
                path = safe_path(self.store.settings.evidence_dir, row["path"]) if row else None
                valid = bool(path) and path.is_file() and path.stat().st_size <= 20_000_000 and hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"]
            except (OSError, ValueError):
                valid = False
            if not valid:
                raise PolicyError("Referenced evidence is missing or failed integrity verification")
            rows.append(row)
        return rows

    def adapt(self, role_id, profile, reason, evidence_ids, *, expected_revision):
        profile, reason = self._profile(profile), _text(reason, "Adaptation reason", 2000)
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 1:
            raise ValueError("Expected revision must be a positive integer")
        with self._mutation_lock():
            self._evidence(evidence_ids)
            role = self.role(role_id)
            if role["revision"] != expected_revision:
                raise PolicyError("Role revision changed; reload before adapting")
            with self.store.connect() as connection:
                changed = connection.execute("UPDATE enterprise_roles SET profile_json=?,revision=revision+1,updated_at=? WHERE id=? AND revision=?",
                                             (canonical_json(profile), now(), role_id, expected_revision)).rowcount
                if changed != 1:
                    raise PolicyError("Role revision changed; reload before adapting")
                audit(connection, "ENTERPRISE_ROLE_ADAPTED", {"role_id": role_id, "old_revision": expected_revision,
                      "revision": expected_revision + 1, "profile": profile, "reason": reason, "evidence_ids": evidence_ids,
                      "grants_tool_authority": False}, role_id, redactor=self.store.redactor)
            return self.role(role_id)

    def feedback(self, assignment_id, result, cause, fix, prevention, evidence_ids, *, idempotency_key):
        key = _text(idempotency_key, "Idempotency key", 300)
        result = _text(result, "Observed outcome", 20).upper()
        if result not in {"SUCCESS", "FAILURE", "UPDATE"}:
            raise ValueError("Observed outcome must be SUCCESS, FAILURE or UPDATE")
        fields = redacted(self.store, {"cause": _text(cause, "Cause", 2000), "fix": _text(fix, "Fix", 2000),
                                      "prevention": _text(prevention, "Prevention", 2000)})
        with self._mutation_lock():
            assignment = self._assignment(assignment_id)
            if assignment["status"] != "ASSIGNED":
                raise PolicyError("Feedback requires an assigned existing mission")
            rows = self._evidence(evidence_ids)
            job_ids = {r["id"] for r in self.store.all("SELECT id FROM jobs WHERE mission_id=?", (assignment["mission_id"],))}
            allowed_traces = {assignment["mission_id"], assignment_id} | job_ids
            if any(row["trace_id"] not in allowed_traces for row in rows):
                raise PolicyError("Feedback evidence must belong to this assignment's mission")
            evidence_ids = [row["id"] for row in rows]
            fingerprint = _fingerprint({"assignment_id": assignment_id, "result": result, **fields, "evidence_ids": evidence_ids})
            with self.store.connect() as connection:
                prior = connection.execute("SELECT * FROM enterprise_lesson_links WHERE idempotency_key=?", (key,)).fetchone()
                if prior:
                    if prior["fingerprint"] != fingerprint:
                        raise PolicyError("Idempotency key was already bound to a different observed lesson")
                    identity = prior["lesson_id"]
                else:
                    identity = uid()
                    connection.execute("INSERT INTO lessons VALUES(?,?,?,?,?,?,?,?)", (identity, "enterprise:" + assignment_id,
                                       result, fields["cause"], fields["fix"], fields["prevention"], evidence_ids[0], now()))
                    connection.execute("INSERT INTO enterprise_lesson_links VALUES(?,?,?,?,?)",
                                       (identity, assignment_id, key, fingerprint, canonical_json(evidence_ids)))
                    audit(connection, "ENTERPRISE_LESSON_RECORDED", {"lesson_id": identity, "assignment_id": assignment_id,
                          "fingerprint": fingerprint, "evidence_ids": evidence_ids, "observation_only": True,
                          "source_code_rewritten": False}, assignment["mission_id"], redactor=self.store.redactor)
            return next(lesson for lesson in self.lessons(assignment["department_id"]) if lesson["id"] == identity)

    def lessons(self, department_id=None):
        sql = ("SELECT l.*,link.assignment_id,link.fingerprint,link.evidence_ids_json,a.department_id FROM lessons l "
               "JOIN enterprise_lesson_links link ON link.lesson_id=l.id JOIN enterprise_assignments a ON a.id=link.assignment_id")
        rows = self.store.all(sql + (" WHERE a.department_id=?" if department_id is not None else "") + " ORDER BY l.created_at DESC,l.id LIMIT 100",
                              (department_id,) if department_id is not None else ())
        result = []
        for row in rows:
            identities = json.loads(row["evidence_ids_json"])
            try:
                self._evidence(identities)
                integrity = _fingerprint({"assignment_id": row["assignment_id"], "result": row["result"],
                                         "cause": row["cause"], "fix": row["fix"], "prevention": row["prevention"],
                                         "evidence_ids": identities}) == row["fingerprint"]
            except PolicyError:
                integrity = False
            result.append({key: value for key, value in row.items() if key not in {"fingerprint", "evidence_ids_json"}} |
                          {"evidence_ids": identities, "integrity_ok": integrity, "observation_only": True,
                           "source_code_rewritten": False})
        return result
