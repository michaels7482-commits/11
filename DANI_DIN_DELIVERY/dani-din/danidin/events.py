"""Durable, ordered local subscriptions over the append-only event ledger.

Delivery is at least once: polling never acknowledges an event. Acknowledging
an event cumulatively acknowledges earlier events for that consumer. Filters
select matching events before applying the batch limit, so unrelated traffic
cannot starve a subscriber. Use one dispatcher process per consumer: callbacks
are not an exactly-once transaction with external effects and confer no rights.
"""
from __future__ import annotations

import asyncio
import inspect
import json
import math

from .storage import canonical_json, now
from .governance import audit, redacted


SCHEMA = """
CREATE TABLE IF NOT EXISTS event_consumers(
 name TEXT PRIMARY KEY, types_json TEXT, last_ack INTEGER NOT NULL DEFAULT 0,
 last_error TEXT, failure_count INTEGER NOT NULL DEFAULT 0,
 created_at REAL NOT NULL, updated_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS event_deliveries(
 consumer TEXT NOT NULL REFERENCES event_consumers(name),
 event_id INTEGER NOT NULL REFERENCES events(id), delivered_at REAL NOT NULL,
 PRIMARY KEY(consumer,event_id));
CREATE TABLE IF NOT EXISTS event_metadata(
 event_id INTEGER PRIMARY KEY REFERENCES events(id), topic TEXT NOT NULL,
 correlation_id TEXT NOT NULL, causation_id INTEGER REFERENCES events(id),
 sequence INTEGER UNIQUE NOT NULL, status TEXT NOT NULL,
 max_attempts INTEGER NOT NULL, created_at REAL NOT NULL, updated_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS event_attempts(
 consumer TEXT NOT NULL REFERENCES event_consumers(name), event_id INTEGER NOT NULL REFERENCES events(id),
 status TEXT NOT NULL, attempts INTEGER NOT NULL, max_attempts INTEGER NOT NULL,
 next_attempt_at REAL NOT NULL, last_error TEXT, created_at REAL NOT NULL, updated_at REAL NOT NULL,
 PRIMARY KEY(consumer,event_id));
"""


class EventBus:
    def __init__(self, store):
        self.store = store
        self._dispatch_locks = {}
        with store.connect() as connection:
            connection.executescript(SCHEMA)
            self._metadata(connection)

    @staticmethod
    def _metadata(connection):
        # Legacy Store.event writers remain compatible; no audit row is changed.
        connection.execute(
            "INSERT OR IGNORE INTO event_metadata(event_id,topic,correlation_id,causation_id,sequence,status,max_attempts,created_at,updated_at) "
            "SELECT id,type,COALESCE(trace_id,''),NULL,id,'PUBLISHED',3,created_at,created_at FROM events"
        )

    @staticmethod
    def _name(consumer):
        if (not isinstance(consumer, str) or not consumer.strip() or len(consumer) > 200
                or any(ord(character) < 32 for character in consumer)):
            raise ValueError("Consumer must be a nonempty bounded name")
        return consumer

    @staticmethod
    def _types(types):
        if types is None:
            return None
        if (not isinstance(types, (list, tuple)) or len(types) > 100
                or any(not isinstance(kind, str) or not kind or len(kind) > 200 for kind in types)):
            raise ValueError("Event types must be a list of at most 100 bounded names")
        return sorted(set(types))

    @staticmethod
    def _state(row):
        result = dict(row)
        result["types"] = json.loads(result["types_json"]) if result["types_json"] is not None else None
        return result

    def publish(self, kind, payload, trace_id="", *, topic=None, correlation_id=None, causation_id=None, max_attempts=3):
        if not isinstance(kind, str) or not kind or len(kind) > 200:
            raise ValueError("Event type must be a nonempty bounded string")
        topic = topic or kind
        correlation_id = trace_id if correlation_id is None else correlation_id
        if not isinstance(topic, str) or not topic or len(topic) > 200 or not isinstance(correlation_id, str) or len(correlation_id) > 300:
            raise ValueError("Event topic/correlation must be bounded strings")
        if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or not 1 <= max_attempts <= 100:
            raise ValueError("Event attempt limit must be 1..100")
        if causation_id is not None and (isinstance(causation_id, bool) or not isinstance(causation_id, int) or causation_id <= 0):
            raise ValueError("Causation must refer to an existing event")
        if len(canonical_json(payload)) > 200000:
            raise ValueError("Event payload too large")
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            if causation_id is not None and not connection.execute("SELECT id FROM events WHERE id=?", (causation_id,)).fetchone():
                raise ValueError("Causation event does not exist")
            record = audit(connection, kind, payload, trace_id, redactor=getattr(self.store, "redactor", None))
            connection.execute("INSERT INTO event_metadata VALUES(?,?,?,?,?,?,?,?,?)", (record["id"], topic, correlation_id, causation_id, record["id"], "PUBLISHED", max_attempts, record["created_at"], record["created_at"]))
        return {**record, "topic": topic, "correlation_id": correlation_id, "causation_id": causation_id, "sequence": record["id"], "status": "PUBLISHED"}

    def register(self, consumer, types=None, start_from=0):
        """Register or resume a subscription without resetting its durable offset.

        A supplied different filter is rejected: create a new consumer to change
        historical responsibility. On restart, omitted filters preserve the
        registered filter and the default start_from never rewinds a subscriber.
        """
        consumer, types = self._name(consumer), self._types(types)
        if isinstance(start_from, bool) or not isinstance(start_from, int) or start_from < 0:
            raise ValueError("Starting event offset must be a nonnegative integer")
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._metadata(connection)
            existing = connection.execute("SELECT * FROM event_consumers WHERE name=?", (consumer,)).fetchone()
            if existing:
                if types is not None and canonical_json(types) != existing["types_json"]:
                    raise ValueError("Existing consumer filter cannot be changed; use a new consumer")
                return self._state(existing)
            latest = connection.execute("SELECT COALESCE(MAX(id),0) FROM events").fetchone()[0]
            if start_from > latest:
                raise ValueError("Starting offset cannot skip future events")
            timestamp = now()
            connection.execute(
                "INSERT INTO event_consumers(name,types_json,last_ack,created_at,updated_at) VALUES(?,?,?,?,?)",
                (consumer, canonical_json(types) if types is not None else None, start_from, timestamp, timestamp),
            )
            return self._state(connection.execute("SELECT * FROM event_consumers WHERE name=?", (consumer,)).fetchone())

    def status(self, consumer):
        row = self.store.one("SELECT * FROM event_consumers WHERE name=?", (self._name(consumer),))
        if row is None:
            raise ValueError("Consumer is not registered")
        return self._state(row)

    def consumers(self):
        return [self._state(row) for row in self.store.all("SELECT * FROM event_consumers ORDER BY name")]

    def poll(self, consumer, limit=100):
        consumer = self._name(consumer)
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError("Event batch limit must be 1..1000")
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            subscription = connection.execute("SELECT * FROM event_consumers WHERE name=?", (consumer,)).fetchone()
            if subscription is None:
                raise ValueError("Consumer is not registered")
            types = json.loads(subscription["types_json"]) if subscription["types_json"] is not None else None
            if types == []:
                return []
            self._metadata(connection)
            query, args = (
                "SELECT e.*,m.topic,m.correlation_id,m.causation_id,m.sequence,m.status AS publication_status,m.max_attempts "
                "FROM events e JOIN event_metadata m ON m.event_id=e.id WHERE e.id>? AND NOT EXISTS "
                "(SELECT 1 FROM event_attempts a WHERE a.consumer=? AND a.event_id=e.id AND a.status='DEAD_LETTER')",
                [subscription["last_ack"], consumer],
            )
            if types is not None:
                query += " AND e.type IN (" + ",".join("?" for _ in types) + ")"
                args.extend(types)
            query += " ORDER BY e.id LIMIT ?"
            args.append(limit)
            events = [dict(row) for row in connection.execute(query, args).fetchall()]
            timestamp = now()
            for event in events:
                connection.execute(
                    "INSERT OR IGNORE INTO event_deliveries(consumer,event_id,delivered_at) VALUES(?,?,?)",
                    (consumer, event["id"], timestamp),
                )
                connection.execute("INSERT OR IGNORE INTO event_attempts VALUES(?,?,?,?,?,?,?,?,?)", (consumer, event["id"], "PENDING", 0, event["max_attempts"], 0, None, timestamp, timestamp))
                attempt = connection.execute("SELECT * FROM event_attempts WHERE consumer=? AND event_id=?", (consumer, event["id"])).fetchone()
                event["delivery_status"], event["attempts"], event["next_attempt_at"] = attempt["status"], attempt["attempts"], attempt["next_attempt_at"]
                event["payload"] = json.loads(event["payload_json"])
            return events

    def ack(self, consumer, event_id):
        consumer = self._name(consumer)
        if isinstance(event_id, bool) or not isinstance(event_id, int) or event_id < 0:
            raise ValueError("Acknowledged event must be a nonnegative integer")
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            subscription = connection.execute("SELECT * FROM event_consumers WHERE name=?", (consumer,)).fetchone()
            if subscription is None:
                raise ValueError("Consumer is not registered")
            previous = subscription["last_ack"]
            if event_id < previous:
                raise ValueError("Acknowledgement cannot move backwards")
            if event_id == previous:
                return self._state(subscription)
            delivered = connection.execute(
                "SELECT 1 FROM event_deliveries WHERE consumer=? AND event_id=?", (consumer, event_id)
            ).fetchone()
            if delivered is None:
                raise ValueError("Consumer cannot acknowledge an event it has not polled")
            latest = connection.execute("SELECT COALESCE(MAX(id),0) FROM events").fetchone()[0]
            if event_id > latest:
                raise ValueError("Acknowledgement exceeds the event ledger")
            connection.execute(
                "UPDATE event_consumers SET last_ack=?,last_error=NULL,updated_at=? WHERE name=?",
                (event_id, now(), consumer),
            )
            connection.execute("DELETE FROM event_deliveries WHERE consumer=? AND event_id<=?", (consumer, event_id))
            connection.execute("UPDATE event_attempts SET status='ACKED',last_error=NULL,updated_at=? WHERE consumer=? AND event_id<=? AND status<>'DEAD_LETTER'", (now(), consumer, event_id))
            return self._state(connection.execute("SELECT * FROM event_consumers WHERE name=?", (consumer,)).fetchone())

    async def dispatch(self, consumer, handler, limit=100, *, retry_delay=0):
        """Call a sync/async handler in order and acknowledge only its successes.

        The first exception stops the batch and persists an error. Failed and
        subsequent events remain available after restart. Cancellation propagates
        and leaves the unfinished event unacknowledged.
        """
        consumer = self._name(consumer)
        if not callable(handler):
            raise ValueError("Event handler must be callable")
        if isinstance(retry_delay, bool) or not isinstance(retry_delay, (int, float)) or not math.isfinite(retry_delay) or not 0 <= retry_delay <= 3600:
            raise ValueError("Event retry delay must be finite and 0..3600 seconds")
        lock = self._dispatch_locks.setdefault(consumer, asyncio.Lock())
        async with lock:
            events = self.poll(consumer, limit)
            handled, error, waiting_retry = 0, None, None
            for event in events:
                attempt = self.store.one("SELECT * FROM event_attempts WHERE consumer=? AND event_id=?", (consumer, event["id"]))
                if attempt["next_attempt_at"] > now():
                    waiting_retry = attempt["next_attempt_at"]
                    break  # Preserve order while the earliest retry backs off.
                if attempt["attempts"] >= attempt["max_attempts"]:
                    error = "Interrupted callback exhausted its retry budget"
                    self.fail_delivery(consumer, event["id"], error, retry_delay=retry_delay)
                    break
                try:
                    self.store.execute("UPDATE event_attempts SET status='RUNNING',attempts=attempts+1,updated_at=? WHERE consumer=? AND event_id=?", (now(), consumer, event["id"]))
                    result = handler(event)
                    if inspect.isawaitable(result):
                        await result
                    self.ack(consumer, event["id"])
                    handled += 1
                except Exception as exception:
                    error = redacted(self.store, f"{type(exception).__name__}: {str(exception)}")[:500]
                    self.fail_delivery(consumer, event["id"], error, retry_delay=retry_delay)
                    self.store.execute(
                        "UPDATE event_consumers SET last_error=?,failure_count=failure_count+1,updated_at=? WHERE name=?",
                        (error, now(), consumer),
                    )
                    break
            return {"consumer": consumer, "delivered": len(events), "handled": handled,
                    "failed": error is not None, "error": error, "last_ack": self.status(consumer)["last_ack"],
                    "waiting_retry": waiting_retry is not None, "next_attempt_at": waiting_retry}

    def fail_delivery(self, consumer, event_id, error, *, retry_delay=0):
        """Persist per-consumer retry/dead-letter state without changing audit rows."""
        consumer = self._name(consumer)
        if not isinstance(retry_delay, (int, float)) or not math.isfinite(retry_delay) or not 0 <= retry_delay <= 3600:
            raise ValueError("Invalid retry delay")
        error = redacted(self.store, str(error))[:500]
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT * FROM event_attempts WHERE consumer=? AND event_id=?", (consumer, event_id)).fetchone()
            if not row or row["status"] in {"ACKED", "DEAD_LETTER"}:
                raise ValueError("Event delivery is not pending")
            attempts = row["attempts"] if row["status"] == "RUNNING" else row["attempts"] + 1
            state = "DEAD_LETTER" if attempts >= row["max_attempts"] else "RETRY"
            delay = min(3600, retry_delay * 2 ** min(attempts - 1, 10))
            connection.execute("UPDATE event_attempts SET status=?,attempts=?,next_attempt_at=?,last_error=?,updated_at=? WHERE consumer=? AND event_id=?", (state, attempts, now() + delay, error, now(), consumer, event_id))
            return dict(connection.execute("SELECT * FROM event_attempts WHERE consumer=? AND event_id=?", (consumer, event_id)).fetchone())

    def dead_letters(self, consumer=None):
        query = "SELECT a.*,m.topic,m.correlation_id,m.causation_id,e.type,e.payload_json FROM event_attempts a JOIN event_metadata m ON m.event_id=a.event_id JOIN events e ON e.id=a.event_id WHERE a.status='DEAD_LETTER'"
        args = ()
        if consumer is not None:
            query += " AND a.consumer=?"
            args = (self._name(consumer),)
        return self.store.all(query + " ORDER BY a.event_id,a.consumer", args)
