"""Persistent, local schedule delivery with leased, idempotent dispatches.

Callbacks receive ``(schedule, dispatch)`` and must deduplicate the persisted
``idempotency_key`` in the same transaction as their own effect. Delivery is
at least once: a process can die after a callback commits and before its
acknowledgement. A lease can also expire during a long callback. This module
does not execute commands, access the network, or grant permissions.

Calendar schedules use IANA time zones (UTC by default). A nonexistent local
time is skipped; an ambiguous local time runs once at its first occurrence.
Cron supports five numeric fields, lists, ranges and steps, with conventional
day-of-month/day-of-week OR matching when both fields are restricted.
"""
from __future__ import annotations

import hashlib
import inspect
import json
import math
import sqlite3
from datetime import date, datetime, time, timedelta, timezone as utc_timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .storage import canonical_json, now, uid


SCHEMA = """
CREATE TABLE IF NOT EXISTS v101_schedules(
 id TEXT PRIMARY KEY, title TEXT NOT NULL, outcome TEXT NOT NULL,
 source_ids_json TEXT NOT NULL, kind TEXT NOT NULL
 CHECK(kind IN ('once','interval','daily','weekly','cron','condition')),
 config_json TEXT NOT NULL, timezone TEXT NOT NULL,
 missed_run_policy TEXT NOT NULL CHECK(missed_run_policy IN ('skip','coalesce','catch_up')),
 misfire_grace_seconds REAL NOT NULL CHECK(misfire_grace_seconds>=0),
 status TEXT NOT NULL CHECK(status IN ('ACTIVE','PAUSED','COMPLETED','CANCELLED')),
 next_run_at REAL, max_attempts INTEGER NOT NULL CHECK(max_attempts BETWEEN 1 AND 20),
 condition_active INTEGER NOT NULL DEFAULT 0 CHECK(condition_active IN (0,1)),
 last_event_id INTEGER NOT NULL DEFAULT 0, last_error TEXT,
 metadata_json TEXT NOT NULL, created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS v101_schedules_due ON v101_schedules(status,next_run_at);
CREATE TABLE IF NOT EXISTS schedule_dispatches(
 id TEXT PRIMARY KEY, schedule_id TEXT NOT NULL REFERENCES v101_schedules(id),
 occurrence_key TEXT NOT NULL, occurrence_at REAL NOT NULL,
 idempotency_key TEXT NOT NULL UNIQUE,
 status TEXT NOT NULL CHECK(status IN ('PENDING','RUNNING','RETRY','DONE','FAILED','SKIPPED')),
 attempts INTEGER NOT NULL DEFAULT 0, max_attempts INTEGER NOT NULL,
 available_at REAL NOT NULL, lease_until REAL, lease_token TEXT,
 context_json TEXT NOT NULL, result_json TEXT, last_error TEXT,
 created_at REAL NOT NULL, started_at REAL, finished_at REAL,
 UNIQUE(schedule_id,occurrence_key)
);
CREATE INDEX IF NOT EXISTS schedule_dispatches_ready ON schedule_dispatches(status,available_at);
"""


def _epoch(value, name="time"):
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError(f"Invalid {name}") from exc
    if isinstance(value, datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(f"{name} requires an explicit timezone")
        value = value.timestamp()
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be an epoch or timezone-aware ISO datetime")
    value = float(value)
    if not math.isfinite(value) or not 0 <= value < 253370764800:
        raise ValueError(f"{name} is outside the supported UTC range")
    return value


def _bounded_number(value, name, lower, upper):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Invalid {name}")
    if not math.isfinite(value) or not lower <= value <= upper:
        raise ValueError(f"{name} must be between {lower} and {upper}")
    return float(value)


def _zone(name):
    # UTC must work on a fresh Windows machine even without an IANA database.
    return utc_timezone.utc if name in {"UTC", "Etc/UTC"} else ZoneInfo(name)


def _clock(value):
    if not isinstance(value, str) or len(value) > 15:
        raise ValueError("time_of_day must be HH:MM or HH:MM:SS")
    try:
        result = time.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("Invalid time_of_day") from exc
    if result.tzinfo is not None:
        raise ValueError("Use the timezone field for calendar schedules")
    return result


def _cron_field(expression, lower, upper):
    values = set()
    for component in expression.split(","):
        pair = component.split("/")
        if len(pair) > 2 or not pair[0]:
            raise ValueError("Invalid cron field")
        step = int(pair[1]) if len(pair) == 2 else 1
        if step < 1 or step > 1000:
            raise ValueError("Invalid cron step")
        span = pair[0]
        if span == "*":
            first, last = lower, upper
        elif "-" in span:
            bounds = span.split("-")
            if len(bounds) != 2:
                raise ValueError("Invalid cron range")
            first, last = map(int, bounds)
        else:
            first = int(span)
            last = upper if len(pair) == 2 else first
        if not lower <= first <= last <= upper:
            raise ValueError("Cron value outside field bounds")
        values.update(range(first, last + 1, step))
    return sorted(values)


def _parse_cron(expression):
    if not isinstance(expression, str) or len(expression) > 200:
        raise ValueError("cron must contain five numeric fields")
    fields = expression.split()
    if len(fields) != 5:
        raise ValueError("cron requires minute hour day month weekday")
    try:
        parts = [_cron_field(field, low, high) for field, (low, high) in
                 zip(fields, ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7)))]
    except (ValueError, OverflowError) as exc:
        raise ValueError("Invalid numeric cron expression") from exc
    parts[4] = sorted({value % 7 for value in parts[4]})
    return {"minute": parts[0], "hour": parts[1], "day": parts[2],
            "month": parts[3], "weekday": parts[4],
            "day_any": fields[2].startswith("*"), "weekday_any": fields[4].startswith("*")}


def _condition(rule):
    if not isinstance(rule, dict):
        raise ValueError("condition must be a closed rule object")
    if "event_type" in rule:
        if set(rule) - {"event_type", "trace_id"}:
            raise ValueError("Unsupported event condition fields")
        if not isinstance(rule["event_type"], str) or not 1 <= len(rule["event_type"]) <= 200:
            raise ValueError("Invalid event_type")
        if "trace_id" in rule and (not isinstance(rule["trace_id"], str) or len(rule["trace_id"]) > 200):
            raise ValueError("Invalid trace_id")
        return dict(rule)
    if set(rule) - {"table", "field", "equals", "id"}:
        raise ValueError("Unsupported condition fields")
    if rule.get("table") not in {"commitments", "missions", "jobs"}:
        raise ValueError("Unsupported condition table")
    if rule.get("field") not in {"state", "status"}:
        raise ValueError("Unsupported condition field")
    if not isinstance(rule.get("equals"), str) or not 1 <= len(rule["equals"]) <= 100:
        raise ValueError("Invalid condition value")
    if "id" in rule and (not isinstance(rule["id"], str) or not 1 <= len(rule["id"]) <= 200):
        raise ValueError("Invalid condition id")
    return dict(rule)


def _decode_schedule(row):
    result = dict(row)
    for field in ("config", "source_ids", "metadata"):
        result[field] = json.loads(result[field + "_json"])
    result["enabled"] = result["status"] == "ACTIVE"
    return result


def _decode_dispatch(row):
    result = dict(row)
    result["context"] = json.loads(result["context_json"])
    result["result"] = json.loads(result["result_json"]) if result["result_json"] is not None else None
    return result


class DurableScheduler:
    """SQLite-backed planner and synchronous dispatch worker, without a daemon dependency."""

    def __init__(self, store):
        self.store = store
        with store.connect() as connection:
            connection.executescript(SCHEMA)

    def create(self, title, outcome="", source_ids=None, *, kind="interval",
               interval_seconds=None, run_at=None, time_of_day=None, weekdays=None,
               cron=None, condition=None, timezone="UTC", missed_run_policy="coalesce",
               start_at=None, max_attempts=3, now_at=None, metadata=None,
               misfire_grace_seconds=60):
        timestamp = _epoch(now() if now_at is None else now_at, "now_at")
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 300:
            raise ValueError("title must contain 1..300 characters")
        if not isinstance(outcome, str) or len(outcome) > 10000:
            raise ValueError("Invalid outcome")
        source_ids = [] if source_ids is None else source_ids
        if not isinstance(source_ids, (list, tuple)) or len(source_ids) > 1000 or any(
                not isinstance(value, str) or not 1 <= len(value) <= 200 for value in source_ids):
            raise ValueError("Invalid source_ids")
        if kind not in {"once", "interval", "daily", "weekly", "cron", "condition"}:
            raise ValueError("Unsupported schedule kind")
        if missed_run_policy not in {"skip", "coalesce", "catch_up"}:
            raise ValueError("Unsupported missed-run policy")
        if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or not 1 <= max_attempts <= 20:
            raise ValueError("max_attempts must be 1..20")
        grace = _bounded_number(misfire_grace_seconds, "misfire_grace_seconds", 0, 86400)
        try:
            if not isinstance(timezone, str) or len(timezone) > 100:
                raise ValueError("Invalid timezone")
            _zone(timezone)
        except (ZoneInfoNotFoundError, TypeError) as exc:
            raise ValueError("Unknown timezone; install tzdata if the OS has no IANA database") from exc
        start = _epoch(start_at, "start_at") if start_at is not None else timestamp
        config = {}
        if kind == "once":
            if run_at is None:
                raise ValueError("once requires run_at")
            next_run = _epoch(run_at, "run_at")
            config["run_at"] = next_run
        elif kind in {"interval", "condition"}:
            interval = _bounded_number(60 if interval_seconds is None and kind == "condition"
                                       else interval_seconds, "interval_seconds", 1, 31536000)
            config["interval_seconds"] = interval
            if kind == "condition":
                config["condition"] = _condition(condition)
                next_run = start
            else:
                next_run = start if start_at is not None else _epoch(timestamp + interval)
        else:
            if kind in {"daily", "weekly"}:
                config["time_of_day"] = _clock(time_of_day).isoformat()
            if kind == "weekly":
                if not isinstance(weekdays, (list, tuple)) or not weekdays or any(
                        isinstance(day, bool) or not isinstance(day, int) or not 0 <= day <= 6 for day in weekdays):
                    raise ValueError("weekdays must contain 0..6 (Monday..Sunday)")
                config["weekdays"] = sorted(set(weekdays))
            if kind == "cron":
                config["cron"] = cron
                config["parsed_cron"] = _parse_cron(cron)
            next_run = self._calendar(kind, config, timezone, start, forward=True, inclusive=True)
        if metadata is None:
            metadata = {}
        if not isinstance(metadata, dict) or len(canonical_json(metadata)) > 10000:
            raise ValueError("metadata must be a bounded JSON object")
        identity = uid()
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            last_event_id = 0
            if kind == "condition" and "event_type" in config["condition"]:
                last_event_id = connection.execute("SELECT COALESCE(MAX(id),0) FROM events").fetchone()[0]
            connection.execute(
                "INSERT INTO v101_schedules(id,title,outcome,source_ids_json,kind,config_json,timezone,"
                "missed_run_policy,misfire_grace_seconds,status,next_run_at,max_attempts,last_event_id,"
                "metadata_json,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,'ACTIVE',?,?,?,?,?,?)",
                (identity, title.strip(), outcome, canonical_json(list(dict.fromkeys(source_ids))), kind,
                 canonical_json(config), timezone, missed_run_policy, grace, next_run, max_attempts,
                 last_event_id, canonical_json(metadata), timestamp, timestamp))
        self.store.event("SCHEDULE_CREATED", {"schedule_id": identity, "kind": kind}, identity)
        return self.get(identity)

    def get(self, schedule_id):
        row = self.store.one("SELECT * FROM v101_schedules WHERE id=?", (schedule_id,))
        if row is None:
            raise ValueError("Unknown schedule")
        return _decode_schedule(row)

    def list(self):
        return [_decode_schedule(row) for row in self.store.all("SELECT * FROM v101_schedules ORDER BY created_at,id")]

    def dispatches(self, schedule_id=None):
        query = "SELECT * FROM schedule_dispatches"
        args = ()
        if schedule_id is not None:
            query += " WHERE schedule_id=?"
            args = (schedule_id,)
        return [_decode_dispatch(row) for row in self.store.all(query + " ORDER BY occurrence_at,id", args)]

    def pause(self, schedule_id):
        return self._set_status(schedule_id, "ACTIVE", "PAUSED")

    def resume(self, schedule_id):
        """Keep the original next-run time; the configured missed-run policy applies."""
        return self._set_status(schedule_id, "PAUSED", "ACTIVE")

    def cancel(self, schedule_id):
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT status FROM v101_schedules WHERE id=?", (schedule_id,)).fetchone()
            if row is None:
                raise ValueError("Unknown schedule")
            if row[0] == "CANCELLED":
                return self.get(schedule_id)
            connection.execute("UPDATE v101_schedules SET status='CANCELLED',updated_at=? WHERE id=?",
                               (now(), schedule_id))
        self.store.event("SCHEDULE_CANCELLED", {"schedule_id": schedule_id}, schedule_id)
        return self.get(schedule_id)

    def _set_status(self, schedule_id, previous, target):
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT status FROM v101_schedules WHERE id=?", (schedule_id,)).fetchone()
            if row is None:
                raise ValueError("Unknown schedule")
            if row[0] not in {previous, target}:
                raise ValueError(f"Cannot transition schedule from {row[0]} to {target}")
            connection.execute("UPDATE v101_schedules SET status=?,updated_at=? WHERE id=?",
                               (target, now(), schedule_id))
        self.store.event("SCHEDULE_" + target, {"schedule_id": schedule_id}, schedule_id)
        return self.get(schedule_id)

    @staticmethod
    def _calendar(kind, config, zone_name, threshold, *, forward, inclusive=False):
        zone = _zone(zone_name)
        local_day = datetime.fromtimestamp(threshold, zone).date()
        direction = 1 if forward else -1
        parsed = config.get("parsed_cron")
        for offset in range(8 * 366):
            try:
                day = local_day + timedelta(days=direction * offset)
            except OverflowError:
                break
            if kind == "weekly" and day.weekday() not in config["weekdays"]:
                continue
            if kind == "cron":
                if day.month not in parsed["month"]:
                    continue
                dom, dow = day.day in parsed["day"], (day.weekday() + 1) % 7 in parsed["weekday"]
                matches = ((dom and dow) if parsed["day_any"] or parsed["weekday_any"] else (dom or dow))
                if not matches:
                    continue
                clocks = [time(hour, minute) for hour in parsed["hour"] for minute in parsed["minute"]]
            else:
                clocks = [_clock(config["time_of_day"])]
            for clock in clocks if forward else reversed(clocks):
                naive = datetime.combine(day, clock)
                candidate = naive.replace(tzinfo=zone, fold=0).timestamp()
                if datetime.fromtimestamp(candidate, zone).replace(tzinfo=None) != naive:
                    continue  # A local clock skipped by daylight saving never existed.
                if ((candidate > threshold or inclusive and candidate == threshold) if forward else
                        (candidate < threshold or inclusive and candidate == threshold)):
                    return _epoch(candidate)
        raise ValueError("Calendar has no matching occurrence within eight years")

    def _after(self, schedule, occurrence):
        if schedule["kind"] == "once":
            return None
        if schedule["kind"] in {"interval", "condition"}:
            return _epoch(occurrence + schedule["config"]["interval_seconds"])
        return self._calendar(schedule["kind"], schedule["config"], schedule["timezone"], occurrence, forward=True)

    def _latest(self, schedule, timestamp):
        first = schedule["next_run_at"]
        if schedule["kind"] == "once":
            return first
        if schedule["kind"] == "interval":
            interval = schedule["config"]["interval_seconds"]
            return first + math.floor((timestamp - first) / interval) * interval
        return self._calendar(schedule["kind"], schedule["config"], schedule["timezone"],
                              timestamp, forward=False, inclusive=True)

    @staticmethod
    def _insert_dispatch(connection, schedule, occurrence, timestamp, *, key=None, context=None, skipped=False):
        occurrence_key = key or "time:" + format(occurrence, ".6f")
        idempotency = hashlib.sha256((schedule["id"] + ":" + occurrence_key).encode()).hexdigest()
        connection.execute(
            "INSERT OR IGNORE INTO schedule_dispatches(id,schedule_id,occurrence_key,occurrence_at,"
            "idempotency_key,status,max_attempts,available_at,context_json,created_at,finished_at,last_error) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (uid(), schedule["id"], occurrence_key, occurrence, idempotency,
             "SKIPPED" if skipped else "PENDING", schedule["max_attempts"], timestamp,
             canonical_json(context or {}), timestamp, timestamp if skipped else None,
             "Missed-run policy skipped this occurrence" if skipped else None))

    def _materialize_condition(self, connection, schedule, timestamp, capacity):
        rule = schedule["config"]["condition"]
        count, error = 0, None
        if "event_type" in rule:
            query = "SELECT id,created_at FROM events WHERE id>? AND type=?"
            args = [schedule["last_event_id"], rule["event_type"]]
            if "trace_id" in rule:
                query += " AND trace_id=?"
                args.append(rule["trace_id"])
            rows = connection.execute(query + " ORDER BY id LIMIT ?", (*args, capacity)).fetchall()
            for row in rows:
                self._insert_dispatch(connection, schedule, row["created_at"], timestamp,
                                      key="event:" + str(row["id"]), context={"event_id": row["id"]})
            count = len(rows)
            watermark = rows[-1]["id"] if rows else connection.execute("SELECT COALESCE(MAX(id),0) FROM events").fetchone()[0]
            connection.execute("UPDATE v101_schedules SET last_event_id=? WHERE id=?", (watermark, schedule["id"]))
            # Leave a full batch immediately eligible; no events are lost between bounded batches.
            next_run = timestamp if len(rows) == capacity else self._after(schedule, timestamp)
        else:
            table, field = rule["table"], rule["field"]  # Closed identifiers validated at creation.
            columns = {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}
            active = False
            if field not in columns:
                error = "Condition state table or field is unavailable"
            else:
                query, args = f"SELECT 1 FROM {table} WHERE {field}=?", [rule["equals"]]
                if "id" in rule:
                    query += " AND id=?"
                    args.append(rule["id"])
                active = connection.execute(query + " LIMIT 1", args).fetchone() is not None
            if active and not schedule["condition_active"]:
                self._insert_dispatch(connection, schedule, timestamp, timestamp, context={"condition": rule})
                count = 1
            connection.execute("UPDATE v101_schedules SET condition_active=? WHERE id=?", (int(active), schedule["id"]))
            next_run = self._after(schedule, timestamp)
        connection.execute("UPDATE v101_schedules SET next_run_at=?,last_error=?,updated_at=? WHERE id=?",
                           (next_run, error, timestamp, schedule["id"]))
        return count

    def _materialize(self, connection, timestamp, capacity):
        due = connection.execute(
            "SELECT * FROM v101_schedules WHERE status='ACTIVE' AND next_run_at<=? ORDER BY next_run_at,id LIMIT ?",
            (timestamp, capacity)).fetchall()
        remaining = capacity
        for row in due:
            if remaining <= 0:
                break
            schedule = _decode_schedule(row)
            if schedule["kind"] == "condition":
                remaining -= self._materialize_condition(connection, schedule, timestamp, remaining)
                continue
            occurrence = schedule["next_run_at"]
            if schedule["missed_run_policy"] == "catch_up":
                while occurrence is not None and occurrence <= timestamp and remaining > 0:
                    self._insert_dispatch(connection, schedule, occurrence, timestamp)
                    remaining -= 1
                    occurrence = self._after(schedule, occurrence)
            else:
                latest = self._latest(schedule, timestamp)
                skipped = (schedule["missed_run_policy"] == "skip" and
                           timestamp - latest > schedule["misfire_grace_seconds"])
                self._insert_dispatch(connection, schedule, latest, timestamp, skipped=skipped,
                                      context={"coalesced_from": occurrence} if latest != occurrence else {})
                remaining -= 1
                occurrence = self._after(schedule, latest)
            connection.execute("UPDATE v101_schedules SET next_run_at=?,status=?,updated_at=? WHERE id=?",
                               (occurrence, "COMPLETED" if occurrence is None else "ACTIVE", timestamp, schedule["id"]))

    @staticmethod
    def _recover(connection, timestamp):
        rows = connection.execute("SELECT id,attempts,max_attempts FROM schedule_dispatches "
                                  "WHERE status='RUNNING' AND lease_until<=?", (timestamp,)).fetchall()
        requeued, failed = 0, 0
        for row in rows:
            exhausted = row["attempts"] >= row["max_attempts"]
            connection.execute("UPDATE schedule_dispatches SET status=?,available_at=?,lease_until=NULL,"
                               "lease_token=NULL,last_error=?,finished_at=? WHERE id=?",
                               ("FAILED" if exhausted else "RETRY", timestamp,
                                "Dispatch lease expired before acknowledgement", timestamp if exhausted else None, row["id"]))
            failed += int(exhausted)
            requeued += int(not exhausted)
        return requeued, failed

    def reconcile(self, *, now_at=None):
        """Recover only expired dispatch leases; live owners are never stolen on boot."""
        timestamp = _epoch(now() if now_at is None else now_at, "now_at")
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            requeued, failed = self._recover(connection, timestamp)
            pending = connection.execute("SELECT COUNT(*) FROM schedule_dispatches WHERE status IN ('PENDING','RETRY')").fetchone()[0]
            overdue = connection.execute("SELECT COUNT(*) FROM v101_schedules WHERE status='ACTIVE' AND next_run_at<=?",
                                         (timestamp,)).fetchone()[0]
        result = {"requeued": requeued, "failed": failed, "pending": pending, "overdue_schedules": overdue}
        self.store.event("SCHEDULE_RECONCILED", result)
        return result

    def tick(self, callback, *, now_at=None, limit=50, lease_seconds=120):
        """Plan and deliver a bounded batch. Retry uses the original idempotency key.

        Callback return values are persisted acknowledgements, not proof that an
        application mission is DONE. Exceptions produce bounded exponential
        retries and eventually FAILED. Callbacks must finish within their lease
        or tolerate duplicate delivery through their own durable idempotence.
        """
        if not callable(callback):
            raise ValueError("A synchronous dispatch callback is required")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError("limit must be 1..1000")
        lease_seconds = _bounded_number(lease_seconds, "lease_seconds", 1, 86400)
        timestamp = _epoch(now() if now_at is None else now_at, "now_at")
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._recover(connection, timestamp)
            self._materialize(connection, timestamp, limit)
        results = []
        for _ in range(limit):
            clock = timestamp if now_at is not None else now()
            token = uid()
            with self.store.connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                row = connection.execute(
                    "SELECT d.* FROM schedule_dispatches d JOIN v101_schedules s ON s.id=d.schedule_id "
                    "WHERE d.status IN ('PENDING','RETRY') AND d.available_at<=? "
                    "AND s.status NOT IN ('PAUSED','CANCELLED') ORDER BY d.available_at,d.occurrence_at,d.id LIMIT 1",
                    (clock,)).fetchone()
                if row is None:
                    break
                connection.execute("UPDATE schedule_dispatches SET status='RUNNING',attempts=attempts+1,"
                                   "lease_until=?,lease_token=?,started_at=? WHERE id=?",
                                   (_epoch(clock + lease_seconds), token, clock, row["id"]))
                dispatch = _decode_dispatch(connection.execute("SELECT * FROM schedule_dispatches WHERE id=?", (row["id"],)).fetchone())
                schedule = _decode_schedule(connection.execute("SELECT * FROM v101_schedules WHERE id=?", (row["schedule_id"],)).fetchone())
            result_json, error = None, None
            try:
                result = callback(schedule, dispatch)
                if inspect.isawaitable(result):
                    if inspect.iscoroutine(result):
                        result.close()
                    raise TypeError("Scheduler callback must be synchronous")
                result_json = canonical_json(result)
                if len(result_json) > 100000:
                    raise ValueError("Dispatch acknowledgement exceeds 100KB")
            except Exception as exc:
                # Avoid copying arbitrary callback data/secrets into diagnostic logs.
                error = type(exc).__name__ + ": dispatch callback did not acknowledge"
            finished = timestamp if now_at is not None else now()
            exhausted = dispatch["attempts"] >= dispatch["max_attempts"]
            status = "DONE" if error is None else "FAILED" if exhausted else "RETRY"
            available = finished + min(3600, 2 ** dispatch["attempts"]) if status == "RETRY" else finished
            with self.store.connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                changed = connection.execute(
                    "UPDATE schedule_dispatches SET status=?,available_at=?,lease_until=NULL,lease_token=NULL,"
                    "result_json=?,last_error=?,finished_at=? WHERE id=? AND status='RUNNING' AND lease_token=?",
                    (status, available, result_json if error is None else None, error,
                     finished if status in {"DONE", "FAILED"} else None, dispatch["id"], token)).rowcount
                persisted = _decode_dispatch(connection.execute("SELECT * FROM schedule_dispatches WHERE id=?", (dispatch["id"],)).fetchone())
            if changed:
                self.store.event("SCHEDULE_DISPATCH_" + status,
                                 {"schedule_id": schedule["id"], "dispatch_id": dispatch["id"],
                                  "idempotency_key": dispatch["idempotency_key"], "attempt": dispatch["attempts"]}, schedule["id"])
            results.append(persisted)
        return results
