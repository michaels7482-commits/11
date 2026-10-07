"""Durable, conservative inference accounting; money is integer micro-USD.

One micro-USD is one millionth of a US dollar. Reservations are charged
against both the UTC calendar-month ceiling and any project/mission limits
inside one SQLite write transaction. An interrupted paid call retains its
reservation until the caller has affirmative evidence that no charge occurred.
This module never authorizes a trial, purchase, subscription, or payment.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import time
import uuid
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .storage import Store


SCHEMA = """
CREATE TABLE IF NOT EXISTS budgets(
 scope TEXT PRIMARY KEY,
 ceiling_microusd INTEGER NOT NULL CHECK(typeof(ceiling_microusd)='integer' AND ceiling_microusd>=0),
 zero_spend INTEGER NOT NULL CHECK(zero_spend IN (0,1)),
 created_at REAL NOT NULL, updated_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS reservations(
 id TEXT PRIMARY KEY, provider TEXT NOT NULL, model TEXT NOT NULL,
 mission_id TEXT NOT NULL DEFAULT '', project_id TEXT NOT NULL DEFAULT '',
 local INTEGER NOT NULL CHECK(local IN (0,1)), free INTEGER NOT NULL CHECK(free IN (0,1)),
 budget_month TEXT NOT NULL, estimated_microusd INTEGER NOT NULL
 CHECK(typeof(estimated_microusd)='integer' AND estimated_microusd>=0),
 charged_microusd INTEGER NOT NULL
 CHECK(typeof(charged_microusd)='integer' AND charged_microusd>=0),
 status TEXT NOT NULL CHECK(status IN ('RESERVED','UNCERTAIN','FINALIZED','RELEASED')),
 created_at REAL NOT NULL, settled_at REAL, reason TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS reservations_month_status ON reservations(budget_month,status);
CREATE INDEX IF NOT EXISTS reservations_mission ON reservations(mission_id);
CREATE INDEX IF NOT EXISTS reservations_project ON reservations(project_id);
CREATE TABLE IF NOT EXISTS usage_ledger(
 id TEXT PRIMARY KEY, reservation_id TEXT NOT NULL UNIQUE REFERENCES reservations(id),
 provider TEXT NOT NULL, model TEXT NOT NULL,
 mission_id TEXT NOT NULL DEFAULT '', project_id TEXT NOT NULL DEFAULT '',
 accounting_kind TEXT NOT NULL CHECK(accounting_kind IN ('LOCAL','CONFIGURED_FREE_QUOTA','PAID')),
 input_tokens INTEGER CHECK(input_tokens IS NULL OR (typeof(input_tokens)='integer' AND input_tokens>=0)),
 output_tokens INTEGER CHECK(output_tokens IS NULL OR (typeof(output_tokens)='integer' AND output_tokens>=0)),
 cached_tokens INTEGER CHECK(cached_tokens IS NULL OR (typeof(cached_tokens)='integer' AND cached_tokens>=0)),
 latency_ms REAL NOT NULL CHECK(latency_ms>=0),
 estimated_microusd INTEGER NOT NULL CHECK(typeof(estimated_microusd)='integer' AND estimated_microusd>=0),
 reported_microusd INTEGER CHECK(reported_microusd IS NULL OR
 (typeof(reported_microusd)='integer' AND reported_microusd>=0)),
 charged_microusd INTEGER NOT NULL CHECK(typeof(charged_microusd)='integer' AND charged_microusd>=0),
 cache_savings_microusd INTEGER CHECK(cache_savings_microusd IS NULL OR
 (typeof(cache_savings_microusd)='integer' AND cache_savings_microusd>=0)),
 cost_status TEXT NOT NULL CHECK(cost_status IN
 ('REPORTED','ESTIMATED_UNKNOWN','LOCAL_ZERO','FREE_QUOTA_ZERO','CONFIRMED_NO_CHARGE')),
 usage_json TEXT NOT NULL, created_at REAL NOT NULL, updated_at REAL NOT NULL);
CREATE INDEX IF NOT EXISTS usage_ledger_created ON usage_ledger(created_at);
CREATE INDEX IF NOT EXISTS usage_ledger_provider_model ON usage_ledger(provider,model);
"""

MAX_MONEY = 2**63 - 1
MICRO_USD = 1_000_000


class BudgetError(ValueError):
    def __init__(self, message: str, code: str = "BUDGET_EXCEEDED"):
        super().__init__(message)
        self.code = code


def _integer(value: Any, name: str) -> int:
    if type(value) is not int or value < 0 or value > MAX_MONEY:
        raise ValueError(f"{name} must be a nonnegative integer within SQLite's range")
    return value


def _text(value: Any, name: str, *, optional: bool = False) -> str:
    if not isinstance(value, str) or len(value) > 512 or (not optional and not value.strip()):
        raise ValueError(f"Invalid {name}")
    if any(ord(char) < 32 for char in value):
        raise ValueError(f"Invalid {name}")
    return value


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _month(timestamp: float) -> str:
    return dt.datetime.fromtimestamp(timestamp, dt.timezone.utc).strftime("%Y-%m")


def estimate_token_cost(
    input_tokens: int,
    output_tokens: int,
    input_microusd_per_million: int,
    output_microusd_per_million: int,
    *,
    cached_tokens: int = 0,
    cached_microusd_per_million: int | None = None,
) -> int:
    """Round a data-driven token price UP without binary floating-point money.

    Input tokens include cache hits. An absent cache price receives no discount.
    The caller must bound maximum output tokens before a paid inference call.
    """
    for name, value in (
        ("input_tokens", input_tokens), ("output_tokens", output_tokens),
        ("input_microusd_per_million", input_microusd_per_million),
        ("output_microusd_per_million", output_microusd_per_million),
        ("cached_tokens", cached_tokens),
    ):
        _integer(value, name)
    if cached_tokens > input_tokens:
        raise ValueError("cached_tokens cannot exceed normalized input_tokens")
    cached_rate = input_microusd_per_million if cached_microusd_per_million is None else _integer(
        cached_microusd_per_million, "cached_microusd_per_million")
    numerator = ((input_tokens - cached_tokens) * input_microusd_per_million
                 + cached_tokens * cached_rate + output_tokens * output_microusd_per_million)
    return _integer((numerator + MICRO_USD - 1) // MICRO_USD, "estimated_microusd")


class Ledger:
    def __init__(self, store: Store):
        self.store = store
        with self.store.connect() as conn:
            conn.executescript(SCHEMA)
            conn.execute("BEGIN IMMEDIATE")
            timestamp = time.time()
            conn.execute("INSERT OR IGNORE INTO budgets VALUES('monthly',0,1,?,?)", (timestamp, timestamp))

    @staticmethod
    def _audit(conn, kind: str, payload: dict, trace_id: str = "") -> None:
        """Use the existing audit-chain format in the same money transaction."""
        previous = conn.execute("SELECT hash FROM events ORDER BY id DESC LIMIT 1").fetchone()
        record = dict(trace_id=trace_id, type=kind, payload_json=_json(payload), created_at=time.time(),
                      prev_hash=previous[0] if previous else "0" * 64)
        digest = hashlib.sha256(_json(record).encode()).hexdigest()
        conn.execute("INSERT INTO events(trace_id,type,payload_json,created_at,prev_hash,hash) VALUES(?,?,?,?,?,?)",
                     (*record.values(), digest))

    @staticmethod
    def _scope(scope: str) -> str:
        _text(scope, "budget scope")
        if scope in {"monthly", "global"}:
            return "monthly"
        if any(scope.startswith(prefix) and len(scope) > len(prefix) for prefix in ("mission:", "project:")):
            return scope
        raise ValueError("Budget scope must be monthly, mission:<id>, or project:<id>")

    @staticmethod
    def _exposure(conn, scope: str, month: str) -> int:
        if scope == "monthly":
            rows = conn.execute("SELECT charged_microusd FROM reservations WHERE budget_month=? "
                                "OR status IN ('RESERVED','UNCERTAIN')", (month,))
        else:
            column, identity = scope.split(":", 1)
            # The column comes exclusively from validated fixed scope prefixes.
            rows = conn.execute(f"SELECT charged_microusd FROM reservations WHERE {column}_id=?", (identity,))
        return sum(row[0] for row in rows)

    def configure_budget(self, scope: str, ceiling_microusd: int, zero_spend: bool = True) -> dict:
        """Explicitly configure a ceiling; paid use needs zero_spend=False.

        Monthly budgets reset by UTC calendar month. Mission/project ceilings
        apply over that scope's lifetime. Lowering a ceiling below current
        exposure is allowed and immediately prevents additional paid calls.
        """
        scope = self._scope(scope)
        ceiling_microusd = _integer(ceiling_microusd, "ceiling_microusd")
        if type(zero_spend) is not bool:
            raise ValueError("zero_spend must be boolean")
        timestamp = time.time()
        with self.store.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("INSERT INTO budgets VALUES(?,?,?,?,?) ON CONFLICT(scope) DO UPDATE SET "
                         "ceiling_microusd=excluded.ceiling_microusd,zero_spend=excluded.zero_spend,"
                         "updated_at=excluded.updated_at",
                         (scope, ceiling_microusd, int(zero_spend), timestamp, timestamp))
            row = dict(conn.execute("SELECT * FROM budgets WHERE scope=?", (scope,)).fetchone())
            self._audit(conn, "budget.configured", row)
        row["zero_spend"] = bool(row["zero_spend"])
        return row

    def reserve(self, provider: str, model: str, estimated_microusd: int,
                mission_id: str = "", project_id: str = "", local: bool = False, free: bool = False) -> dict:
        provider, model = _text(provider, "provider"), _text(model, "model")
        mission_id, project_id = _text(mission_id, "mission_id", optional=True), _text(project_id, "project_id", optional=True)
        if type(local) is not bool or type(free) is not bool:
            raise ValueError("local and free must be boolean")
        if estimated_microusd is None:
            raise BudgetError("An unknown paid cost cannot be reserved", "COST_UNKNOWN")
        estimated_microusd = _integer(estimated_microusd, "estimated_microusd")
        if (local or free) and estimated_microusd:
            raise BudgetError("Local/free accounting cannot hide a nonzero monetary cost", "COST_MISMATCH")
        timestamp = time.time()
        month = _month(timestamp)
        row = dict(id=uuid.uuid4().hex, provider=provider, model=model, mission_id=mission_id,
                   project_id=project_id, local=int(local), free=int(free), budget_month=month,
                   estimated_microusd=estimated_microusd, charged_microusd=estimated_microusd,
                   status="RESERVED", created_at=timestamp, settled_at=None, reason="")
        with self.store.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if not (local or free):
                scopes = ["monthly"] + (["mission:" + mission_id] if mission_id else []) + (["project:" + project_id] if project_id else [])
                for scope in scopes:
                    budget = conn.execute("SELECT * FROM budgets WHERE scope=?", (scope,)).fetchone()
                    if budget is None:
                        if scope == "monthly":
                            raise BudgetError("Monthly budget is missing; paid inference is disabled", "ZERO_SPEND")
                        continue
                    if budget["zero_spend"]:
                        raise BudgetError(f"ZERO_SPEND blocks paid inference for {scope}", "ZERO_SPEND")
                    if budget["ceiling_microusd"] == 0:
                        raise BudgetError(f"Paid inference requires a positive {scope} ceiling")
                    if self._exposure(conn, scope, month) + estimated_microusd > budget["ceiling_microusd"]:
                        raise BudgetError(f"Reservation would exceed {scope} hard ceiling")
                if estimated_microusd == 0:
                    raise BudgetError("Paid inference requires a conservative positive cost bound", "COST_UNKNOWN")
            conn.execute("INSERT INTO reservations VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", tuple(row.values()))
            self._audit(conn, "usage.reserved", row, mission_id)
        return row

    @staticmethod
    def _usage(usage: dict) -> dict:
        if not isinstance(usage, dict):
            raise ValueError("usage must be a mapping")
        result = {}
        for name, aliases in (
            ("input_tokens", ("input_tokens", "prompt_tokens")),
            ("output_tokens", ("output_tokens", "completion_tokens")),
            ("cached_tokens", ("cached_tokens", "cache_read_input_tokens")),
        ):
            value = next((usage[key] for key in aliases if usage.get(key) is not None), None)
            result[name] = None if value is None else _integer(value, name)
        for name in ("cache_savings_microusd", "input_microusd_per_million", "cached_microusd_per_million"):
            if usage.get(name) is not None:
                result[name] = _integer(usage[name], name)
        return result

    @staticmethod
    def _savings(usage: dict) -> int | None:
        if "cache_savings_microusd" in usage:
            return usage["cache_savings_microusd"]
        cached, regular, discounted = (usage.get(key) for key in (
            "cached_tokens", "input_microusd_per_million", "cached_microusd_per_million"))
        if None in (cached, regular, discounted):
            return None
        # Round savings DOWN so the estimate cannot exaggerate a discount.
        return _integer(cached * max(0, regular - discounted) // MICRO_USD, "cache_savings_microusd")

    def finalize(self, reservation_id: str, usage: dict, reported_microusd: int | None = None,
                 latency_ms: float = 0) -> dict:
        reservation_id = _text(reservation_id, "reservation_id")
        normalized = self._usage(usage)
        if reported_microusd is not None:
            reported_microusd = _integer(reported_microusd, "reported_microusd")
        if isinstance(latency_ms, bool) or not isinstance(latency_ms, (int, float)) or not math.isfinite(latency_ms) or latency_ms < 0:
            raise ValueError("latency_ms must be finite and nonnegative")
        with self.store.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            reservation = conn.execute("SELECT * FROM reservations WHERE id=?", (reservation_id,)).fetchone()
            if reservation is None:
                raise ValueError("Unknown reservation")
            previous = conn.execute("SELECT * FROM usage_ledger WHERE reservation_id=?", (reservation_id,)).fetchone()
            if reservation["status"] == "RELEASED":
                raise BudgetError("A released reservation cannot be finalized", "INVALID_STATE")
            if reservation["local"]:
                if reported_microusd not in (None, 0):
                    raise BudgetError("Local accounting cannot conceal a reported paid charge", "COST_MISMATCH")
                charged, status, kind, cost_status = 0, "FINALIZED", "LOCAL", "LOCAL_ZERO"
            elif reservation["free"] and reported_microusd in (None, 0):
                charged, status, kind, cost_status = 0, "FINALIZED", "CONFIGURED_FREE_QUOTA", "FREE_QUOTA_ZERO"
            else:
                if reservation["free"]:
                    # A provider contradicting a free quota is a real bill, never a zero-cost receipt.
                    conn.execute("UPDATE reservations SET free=0 WHERE id=?", (reservation_id,))
                    self._audit(conn, "usage.free_quota_contradicted", {"reservation_id": reservation_id,
                                "reported_microusd": reported_microusd}, reservation["mission_id"])

                charged = reservation["estimated_microusd"] if reported_microusd is None else reported_microusd
                status = "UNCERTAIN" if reported_microusd is None else "FINALIZED"
                kind, cost_status = "PAID", "ESTIMATED_UNKNOWN" if reported_microusd is None else "REPORTED"
            if previous is not None and reservation["status"] == "FINALIZED":
                # Retrying settlement never creates duplicate usage or silently alters a known bill.
                if previous["usage_json"] != _json(normalized) or previous["reported_microusd"] != reported_microusd:
                    raise BudgetError("Finalized usage cannot be changed", "INVALID_STATE")
                return dict(previous)
            timestamp = time.time()
            record = dict(id=previous["id"] if previous else uuid.uuid4().hex, reservation_id=reservation_id,
                          provider=reservation["provider"], model=reservation["model"], mission_id=reservation["mission_id"],
                          project_id=reservation["project_id"], accounting_kind=kind,
                          input_tokens=normalized["input_tokens"], output_tokens=normalized["output_tokens"],
                          cached_tokens=normalized["cached_tokens"], latency_ms=latency_ms,
                          estimated_microusd=reservation["estimated_microusd"], reported_microusd=reported_microusd,
                          charged_microusd=charged, cache_savings_microusd=self._savings(normalized), cost_status=cost_status,
                          usage_json=_json(normalized), created_at=previous["created_at"] if previous else timestamp,
                          updated_at=timestamp)
            if previous is None:
                conn.execute("INSERT INTO usage_ledger (" + ",".join(record) + ") VALUES(" +
                             ",".join("?" for _ in record) + ")", tuple(record.values()))
            else:
                columns = [key for key in record if key not in {"id", "reservation_id", "created_at"}]
                conn.execute("UPDATE usage_ledger SET " + ",".join(key + "=?" for key in columns) + " WHERE id=?",
                             (*[record[key] for key in columns], record["id"]))
            conn.execute("UPDATE reservations SET charged_microusd=?,status=?,settled_at=? WHERE id=?",
                         (charged, status, timestamp, reservation_id))
            self._audit(conn, "usage.finalized", record, reservation["mission_id"])
        return record

    def release(self, reservation_id: str, confirmed_no_charge: bool = False, reason: str = "cancelled") -> dict:
        """A cancellation alone cannot prove that a paid provider did not bill."""
        reservation_id = _text(reservation_id, "reservation_id")
        reason = _text(reason, "reason", optional=True)
        if type(confirmed_no_charge) is not bool:
            raise ValueError("confirmed_no_charge must be boolean")
        with self.store.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            current = conn.execute("SELECT * FROM reservations WHERE id=?", (reservation_id,)).fetchone()
            if current is None:
                raise ValueError("Unknown reservation")
            row = dict(current)
            if row["status"] == "RELEASED":
                return row
            if row["status"] == "FINALIZED":
                raise BudgetError("Settled usage cannot be released", "INVALID_STATE")
            safe_release = confirmed_no_charge or row["local"] or row["free"]
            row.update(status="RELEASED" if safe_release else "UNCERTAIN",
                       charged_microusd=0 if safe_release else row["charged_microusd"],
                       settled_at=time.time(), reason=reason)
            conn.execute("UPDATE reservations SET status=?,charged_microusd=?,settled_at=?,reason=? WHERE id=?",
                         (row["status"], row["charged_microusd"], row["settled_at"], row["reason"], reservation_id))
            if safe_release:
                conn.execute("UPDATE usage_ledger SET charged_microusd=0,cost_status='CONFIRMED_NO_CHARGE',updated_at=? "
                             "WHERE reservation_id=?", (row["settled_at"], reservation_id))
            self._audit(conn, "usage.released", {**row, "confirmed_no_charge": confirmed_no_charge}, row["mission_id"])
        return row

    @staticmethod
    def _aggregate(reservations: list[dict], usage: list[dict]) -> dict:
        result = dict(calls=len(reservations), finalized_calls=sum(row["status"] == "FINALIZED" for row in reservations),
                      unresolved_calls=sum(row["status"] in {"RESERVED", "UNCERTAIN"} for row in reservations),
                      charged_microusd=sum(row["charged_microusd"] for row in reservations),
                      estimated_microusd=sum(row["estimated_microusd"] for row in reservations),
                      reported_microusd=sum(row["reported_microusd"] or 0 for row in usage),
                      latency_ms=sum(row["latency_ms"] for row in usage),
                      cache_savings_microusd=sum(row["cache_savings_microusd"] or 0 for row in usage),
                      cache_savings_known_calls=sum(row["cache_savings_microusd"] is not None for row in usage),
                      reported_cost_known_calls=sum(row["reported_microusd"] is not None for row in usage))
        for name in ("input_tokens", "output_tokens", "cached_tokens"):
            result[name] = sum(row[name] or 0 for row in usage)
            result[name + "_known_calls"] = sum(row[name] is not None for row in usage)
        result["reserved_microusd"] = sum(row["charged_microusd"] for row in reservations if row["status"] == "RESERVED")
        result["uncertain_microusd"] = sum(row["charged_microusd"] for row in reservations if row["status"] == "UNCERTAIN")
        return result

    def summary(self) -> dict:
        """Return truthful usage totals and budget exposure from one read snapshot."""
        timestamp = time.time()
        month = _month(timestamp)
        today = dt.datetime.fromtimestamp(timestamp, dt.timezone.utc).date().isoformat()
        with self.store.connect() as conn:
            conn.execute("BEGIN")
            reservations = [dict(row) for row in conn.execute("SELECT * FROM reservations ORDER BY created_at,id")]
            usage = [dict(row) for row in conn.execute("SELECT * FROM usage_ledger ORDER BY created_at,id")]
            budgets = [dict(row) for row in conn.execute("SELECT * FROM budgets ORDER BY scope")]
            for budget in budgets:
                budget["zero_spend"] = bool(budget["zero_spend"])
                budget["consumed_microusd"] = self._exposure(conn, budget["scope"], month)
                budget["remaining_microusd"] = max(0, budget["ceiling_microusd"] - budget["consumed_microusd"])
                budget["over_ceiling"] = budget["consumed_microusd"] > budget["ceiling_microusd"]
        usage_by_reservation = {row["reservation_id"]: row for row in usage}

        def group(rows: list[dict]) -> dict:
            return self._aggregate(rows, [usage_by_reservation[row["id"]] for row in rows if row["id"] in usage_by_reservation])

        def day(row: dict) -> str:
            return dt.datetime.fromtimestamp(row["created_at"], dt.timezone.utc).date().isoformat()

        monthly = next(budget for budget in budgets if budget["scope"] == "monthly")
        providers = {key: group([row for row in reservations if row["provider"] == key])
                     for key in sorted({row["provider"] for row in reservations})}
        models = {key: group([row for row in reservations if row["provider"] + ":" + row["model"] == key])
                  for key in sorted({row["provider"] + ":" + row["model"] for row in reservations})}
        month_rows = [row for row in reservations if row["budget_month"] == month or row["status"] in {"RESERVED", "UNCERTAIN"}]
        return dict(currency="USD", unit="microusd", money_scale=MICRO_USD, timezone="UTC", date=today, month_key=month,
                    zero_spend=monthly["zero_spend"], hard_ceiling_microusd=monthly["ceiling_microusd"],
                    today=group([row for row in reservations if day(row) == today]), month=group(month_rows),
                    daily={key: group([row for row in reservations if day(row) == key]) for key in sorted({day(row) for row in reservations})},
                    monthly={key: group([row for row in reservations if row["budget_month"] == key])
                             for key in sorted({row["budget_month"] for row in reservations})},
                    providers=providers, models=models, budgets=budgets, total=group(reservations))
