"""STUDIO SHMIDT / V101 -- isolated candidate, NO LIVE integration.

Authenticated, owner-bound native receipt protocol for the EXISTING single-worker
mission engine. No worker, server, scheduler, queue, secrets or migration is
automatically created. Privileged writer must explicitly wire the real native
signer, SecretStore, pinned artifact, owner session and transaction.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import sqlite3
from typing import Callable

DOMAIN = b"STUDIO_SHMIDT/V101/OWNER_NATIVE_EXECUTION_RECEIPT/V2"
FIELDS = frozenset((
    "version", "key_version", "owner_approval_id", "mission_id", "job_id",
    "device_id", "holder", "fencing_token", "idempotency_key",
    "audit_event_id", "audit_event_hash", "artifact_sha256",
    "result_sha256", "issued_at", "expires_at", "nonce"
))
TEXT = ("key_version", "owner_approval_id", "mission_id", "job_id",
        "device_id", "holder", "idempotency_key", "nonce")
HASHES = ("audit_event_hash", "artifact_sha256", "result_sha256")
HEX = re.compile(r"^[0-9a-f]{64}$")
SCHEMA = """
CREATE TABLE IF NOT EXISTS native_receipts_v2_consumed(
  job_id TEXT PRIMARY KEY NOT NULL,
  mission_id TEXT NOT NULL,
  approval_id TEXT NOT NULL,
  nonce TEXT UNIQUE NOT NULL,
  signature TEXT UNIQUE NOT NULL,
  payload_json TEXT NOT NULL,
  key_version TEXT NOT NULL,
  committed_at INTEGER NOT NULL
)
"""

class ReceiptDenied(ValueError):
    """The proposed proof did not satisfy existing, trusted authority."""

def canonical(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def _secret(value: bytes) -> bytes:
    if type(value) is not bytes or len(value) < 32:
        raise ReceiptDenied("Existing native signer key unavailable")
    return hmac.new(value, DOMAIN, hashlib.sha256).digest()

def _valid_payload(p, at_time):
    if not isinstance(p, dict) or set(p) != FIELDS:
        raise ReceiptDenied("Receipt schema/version is not exact")
    if type(p["version"]) is not int or p["version"] != 2:
        raise ReceiptDenied("Only authenticated V2 is permitted")
    for name in TEXT:
        value = p[name]
        if not isinstance(value, str) or not 1 <= len(value) <= 180 or value != value.strip() or any(ord(c) < 33 for c in value):
            raise ReceiptDenied("Invalid receipt identity field: " + name)
    if len(p["nonce"]) < 12:
        raise ReceiptDenied("Receipt nonce is insufficient")
    for name in HASHES:
        if not isinstance(p[name], str) or not HEX.fullmatch(p[name]):
            raise ReceiptDenied("Invalid digest: " + name)
    for name in ("fencing_token", "audit_event_id", "issued_at", "expires_at"):
        if type(p[name]) is not int or p[name] < 1:
            raise ReceiptDenied("Invalid receipt integer: " + name)
    if p["expires_at"] <= p["issued_at"] or p["expires_at"] - p["issued_at"] > 300:
        raise ReceiptDenied("Unbounded lifetime")
    if type(at_time) is not int or not p["issued_at"] <= at_time < p["expires_at"]:
        raise ReceiptDenied("Receipt outside validity window")

def _stop(reader: Callable[[], bool]):
    if not callable(reader):
        raise ReceiptDenied("Owner STOP reader unavailable")
    try:
        state = reader()
    except Exception as exc:
        raise ReceiptDenied("Owner STOP cannot be established") from exc
    if state is not False:
        raise ReceiptDenied("Owner STOP active or unknown")

def _audit_payload_scope(payload_json, p):
    """Demand explicit authenticated event-to-job and event-to-mission identity."""
    def no_duplicate_keys(pairs):
        record = {}
        for key, value in pairs:
            if key in record:
                raise ValueError("Duplicate audit payload key")
            record[key] = value
        return record
    try:
        details = json.loads(payload_json, object_pairs_hook=no_duplicate_keys)
    except (TypeError, ValueError):
        return False
    return (type(details) is dict
            and type(details.get("job_id")) is str
            and type(details.get("mission_id")) is str
            and details["job_id"] == p["job_id"]
            and details["mission_id"] == p["mission_id"])


def _authority(conn, p, now):
    """Read authoritative rows from the existing SQLite transaction, not model text."""
    conn.row_factory = sqlite3.Row
    ap = conn.execute(
        "SELECT action_type,status,expires_at,preview_json FROM approvals WHERE id=?",
        (p["owner_approval_id"],)).fetchone()
    if ap is None or ap["action_type"] != "sovereign.dispatch" or ap["status"] != "EXECUTING" or ap["expires_at"] <= now:
        raise ReceiptDenied("Scoped owner approval is not actively executing")
    try:
        scope = json.loads(ap["preview_json"])
    except (ValueError, TypeError) as exc:
        raise ReceiptDenied("Owner approval scope unreadable") from exc
    if (not isinstance(scope, dict)
        or scope.get("mission_id") != p["mission_id"]
        or scope.get("device_id") != p["device_id"]
        or scope.get("idempotency_key") != p["idempotency_key"]):
        raise ReceiptDenied("Receipt does not match owner-approved scope")
    binding = conn.execute(
        "SELECT approval_id,device_id,holder,fencing_token,lease_expires,"
        " idempotency_key,state FROM sovereign_execution_bindings WHERE mission_id=?",
        (p["mission_id"],)).fetchone()
    if (binding is None or binding["state"] != "RUNNING"
        or binding["approval_id"] != p["owner_approval_id"]
        or binding["device_id"] != p["device_id"]
        or binding["holder"] != p["holder"]
        or binding["fencing_token"] != p["fencing_token"]
        or binding["idempotency_key"] != p["idempotency_key"]
        or binding["lease_expires"] <= now):
        raise ReceiptDenied("Exclusive writer, lease or fence not verified")
    job = conn.execute("SELECT mission_id,status FROM jobs WHERE id=?",
                       (p["job_id"],)).fetchone()
    if job is None or job["mission_id"] != p["mission_id"] or job["status"] != "RUNNING":
        raise ReceiptDenied("Expected RUNNING job missing")
    try:
        event = conn.execute("SELECT hash,type,payload_json FROM events WHERE id=?",
                             (p["audit_event_id"],)).fetchone()
    except sqlite3.Error as exc:
        raise ReceiptDenied("Native audit event scope unavailable") from exc
    if (event is None or event["type"] != "JOB_RESULT_RECEIPT"
        or not hmac.compare_digest(event["hash"], p["audit_event_hash"])
        or not _audit_payload_scope(event["payload_json"], p)):
        raise ReceiptDenied("Native event must bind this job, mission, type and hash")
    return True

def _mac(payload, secret: bytes) -> str:
    return hmac.new(_secret(secret), canonical(payload), hashlib.sha256).hexdigest()

def issue_after_native_action(conn, payload, *, secret, result, artifact_sha256,
                              now, stop_reader):
    """Privileged existing worker ONLY, after real action & pinned file hash.

    This method refuses a detached caller that cannot prove a live DB claim.
    It neither reads nor creates production secrets; the caller provides a
    scoped SecretStore key through the existing owner-authenticated runtime.
    """
    if not conn.in_transaction:
        raise ReceiptDenied("An existing BEGIN IMMEDIATE transaction is mandatory")
    _valid_payload(payload, now)
    _stop(stop_reader)
    _authority(conn, payload, now)
    if (not isinstance(artifact_sha256, str)
        or not HEX.fullmatch(artifact_sha256)
        or not hmac.compare_digest(payload["artifact_sha256"], artifact_sha256)
        or not hmac.compare_digest(payload["result_sha256"], sha256(canonical(result)))):
        raise ReceiptDenied("Real artifact/result digest mismatch")
    return {"payload": dict(payload), "signature": _mac(payload, secret)}

def consume_once(conn, receipt, *, secret, expected_result, trusted_artifact_sha,
                 now, stop_reader):
    """Atomically record one trusted receipt; caller commits with job DONE.

    DO NOT treat this as a standalone engine. Schema must be installed by the
    sole migration writer before this transaction; no implicit schema changes.
    """
    if not conn.in_transaction:
        raise ReceiptDenied("Must execute within the existing writer transaction")
    if not isinstance(receipt, dict) or set(receipt) != {"payload", "signature"}:
        raise ReceiptDenied("Missing signed receipt")
    p, signature = receipt["payload"], receipt["signature"]
    _valid_payload(p, now)
    _stop(stop_reader)
    _authority(conn, p, now)
    if (not isinstance(signature, str) or not HEX.fullmatch(signature)
        or not hmac.compare_digest(_mac(p, secret), signature)):
        raise ReceiptDenied("Unsigned, forged, or wrong-key native proof")
    if (not isinstance(trusted_artifact_sha, str)
        or not HEX.fullmatch(trusted_artifact_sha)
        or not hmac.compare_digest(trusted_artifact_sha, p["artifact_sha256"])
        or not hmac.compare_digest(sha256(canonical(expected_result)), p["result_sha256"])):
        raise ReceiptDenied("Trusted artifact or result changed")
    try:
        conn.execute(
            "INSERT INTO native_receipts_v2_consumed"
            "(job_id,mission_id,approval_id,nonce,signature,payload_json,key_version,committed_at)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (p["job_id"],p["mission_id"],p["owner_approval_id"],p["nonce"],
             signature,canonical(p).decode("utf-8"),p["key_version"],now))
    except sqlite3.IntegrityError as exc:
        raise ReceiptDenied("Duplicate job, replayed nonce, or receipt") from exc
    return {"verified": True, "job_id":p["job_id"], "receipt_sha256":sha256(canonical(receipt))}

def verify_persisted_after_restart(conn, receipt, *, secret, expected_result,
                                   trusted_artifact_sha):
    """Read-only recovery check: never changes job state or replays side effects."""
    if not isinstance(receipt, dict) or set(receipt) != {"payload","signature"}:
        return False
    p, sig = receipt["payload"], receipt["signature"]
    try:
        _valid_payload(p, p["issued_at"])
        if not isinstance(sig,str) or not HEX.fullmatch(sig):
            return False
        if not hmac.compare_digest(_mac(p, secret),sig):
            return False
        if not hmac.compare_digest(p["result_sha256"], sha256(canonical(expected_result))):
            return False
        if not isinstance(trusted_artifact_sha,str) or not hmac.compare_digest(p["artifact_sha256"],trusted_artifact_sha):
            return False
        conn.row_factory = sqlite3.Row
        # Durable proof is not completion: recovery must reject pre-commit,
        # rolled-back or reopened work even if a valid receipt row survived.
        # This query is read-only, within the EXISTING V101 database.
        row=conn.execute("""
            SELECT r.signature,r.mission_id,r.approval_id,r.payload_json,
                   j.status AS job_status,j.mission_id AS job_mission_id,
                   b.state AS binding_state,b.approval_id AS binding_approval_id,
                   b.device_id AS binding_device_id,b.holder AS binding_holder,
                   b.fencing_token AS binding_fence,b.idempotency_key AS binding_key,
                   a.status AS approval_status,
                   e.payload_json AS event_payload_json
              FROM native_receipts_v2_consumed r
              JOIN jobs j ON j.id=r.job_id
              JOIN sovereign_execution_bindings b ON b.mission_id=r.mission_id
              JOIN approvals a ON a.id=r.approval_id
              JOIN events e ON e.id=? AND e.hash=? AND e.type='JOB_RESULT_RECEIPT'
             WHERE r.job_id=?
        """,(p["audit_event_id"],p["audit_event_hash"],p["job_id"])).fetchone()
        return bool(row
            and hmac.compare_digest(row["signature"],sig)
            and row["mission_id"]==p["mission_id"]
            and row["approval_id"]==p["owner_approval_id"]
            and row["payload_json"]==canonical(p).decode("utf-8")
            and _audit_payload_scope(row["event_payload_json"],p)
            and row["job_status"]=="DONE"
            and row["job_mission_id"]==p["mission_id"]
            and row["binding_state"]=="DONE"
            and row["binding_approval_id"]==p["owner_approval_id"]
            and row["binding_device_id"]==p["device_id"]
            and row["binding_holder"]==p["holder"]
            and row["binding_fence"]==p["fencing_token"]
            and row["binding_key"]==p["idempotency_key"]
            and row["approval_status"]=="EXECUTED")
    except (KeyError, TypeError, ValueError, sqlite3.Error):
        return False
