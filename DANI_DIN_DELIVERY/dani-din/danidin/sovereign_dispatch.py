"""Dani-Din V101: fail-closed, pure dispatch gate; never executes or creates a queue.

Acceptance of a task requires a *durable commit in the existing queue* before this
module returns READY. No transport, GUI, model or OS side effect occurs here.
A proof from a device is checked with its per-device HMAC secret (not in source).
This gate cannot tell whether an OS process actually ran; side-effect receipts
and fencing checks are the responsibility of the one configured executor.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import hashlib
import hmac
import json
import re
import time
from typing import Mapping


ID = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.:@/\-]{0,127}$")
FINGERPRINT = re.compile(r"^[a-f0-9]{64}$")
MAX_ATTESTATION_AGE = 90
MAX_CLOCK_SKEW = 10


class Decision(str, Enum):
    READY = "READY"
    STOPPED = "STOPPED"
    WAITING_DEVICE = "WAITING_DEVICE"
    EXPIRED = "EXPIRED"
    UNAUTHORIZED = "UNAUTHORIZED"
    WRONG_DEVICE = "WRONG_DEVICE"
    NOT_DURABLE = "NOT_DURABLE"
    RECONCILE_REQUIRED = "RECONCILE_REQUIRED"
    ALREADY_DONE = "ALREADY_DONE"
    BUSY = "BUSY"
    ACTION_BLOCKED = "ACTION_BLOCKED"


@dataclass(frozen=True)
class Assignment:
    task_id: str
    owner: str
    device_id: str
    fingerprint: str
    capability: str
    idempotency_key: str
    not_after: int
    owner_granted: bool
    durable_receipt: str
    existing_state: str = "QUEUED"
    paid: bool = False
    irreversible: bool = False
    private_export: bool = False
    gui: bool = False
    personal_browser: bool = False
    cost_limit_nis: int = 0
    allow_desktop: bool = False


@dataclass(frozen=True)
class Observation:
    device_id: str
    fingerprint: str
    observed_at: int
    nonce: str
    signature: str
    transport: str = "LOCAL_AGENT_HMAC"


@dataclass(frozen=True)
class ExecutorLease:
    holder: str
    task_id: str
    fencing_token: int
    not_after: int
    durable: bool


def attestation_payload(device_id: str, fingerprint: str, observed_at: int, nonce: str) -> bytes:
    """Canonical signed representation shared with a future local agent."""
    if not isinstance(observed_at, int) or isinstance(observed_at, bool):
        raise ValueError("Timestamp must be integer Unix seconds")
    for name, item in (("device_id", device_id), ("nonce", nonce)):
        if not isinstance(item, str) or not ID.fullmatch(item):
            raise ValueError("Invalid " + name)
    if not isinstance(fingerprint, str) or not FINGERPRINT.fullmatch(fingerprint):
        raise ValueError("Invalid SHA-256 hardware fingerprint")
    return json.dumps([device_id, fingerprint, observed_at, nonce], separators=(",", ":"), ensure_ascii=True).encode("ascii")


def sign_observation(secret: bytes, device_id: str, fingerprint: str, observed_at: int, nonce: str) -> Observation:
    if not isinstance(secret, bytes) or len(secret) < 32:
        raise ValueError("Device secret must contain at least 256 bits")
    signature = hmac.new(secret, attestation_payload(device_id, fingerprint, observed_at, nonce), hashlib.sha256).hexdigest()
    return Observation(device_id, fingerprint, observed_at, nonce, signature)


def check_observation(observation: Observation | None, secret: bytes | None, *, now: int) -> bool:
    if not isinstance(observation, Observation) or not isinstance(secret, bytes) or len(secret) < 32:
        return False
    if observation.transport != "LOCAL_AGENT_HMAC":
        return False
    if not isinstance(now, int) or isinstance(now, bool):
        return False
    try:
        payload = attestation_payload(observation.device_id, observation.fingerprint, observation.observed_at, observation.nonce)
    except (ValueError, TypeError):
        return False
    if not (0 <= now - observation.observed_at <= MAX_ATTESTATION_AGE) and not (0 <= observation.observed_at - now <= MAX_CLOCK_SKEW):
        return False
    return hmac.compare_digest(hmac.new(secret, payload, hashlib.sha256).hexdigest(), observation.signature)


def decide(
    assignment: Assignment,
    observation: Observation | None,
    secret: bytes | None,
    lease: ExecutorLease | None,
    *,
    now: int,
    owner_stopped: bool,
    permitted_capabilities: frozenset[str],
    expected_lease_holder: str,
    last_fencing_token: int,
    desktop_id: str,
    protected_gui_window: bool = False,
    durable_receipt_verified: bool = False,
) -> Decision:
    """Pure preflight only. Caller must claim exactly one lease atomically first.

    A safe READY is *not* a receipt that the task executed. No exception path
    allows a fallback device, a payment, or a lost uncertain action to proceed.
    """
    if not isinstance(assignment, Assignment) or not isinstance(now, int) or isinstance(now, bool):
        return Decision.UNAUTHORIZED
    if owner_stopped:
        return Decision.STOPPED
    if assignment.existing_state == "DONE_VERIFIED":
        return Decision.ALREADY_DONE
    if assignment.existing_state in {"RUNNING_UNCERTAIN", "UNKNOWN", "DISPATCHED_UNACKNOWLEDGED", "ACTION_UNCERTAIN"}:
        return Decision.RECONCILE_REQUIRED
    if assignment.existing_state != "QUEUED":
        return Decision.UNAUTHORIZED
    if assignment.not_after <= now:
        return Decision.EXPIRED
    if not assignment.owner_granted or assignment.owner != "master":
        return Decision.UNAUTHORIZED
    # A 64-character hash-shaped string is not proof of a SQLite COMMIT.
    # Only the trusted queue adapter, after checking the stored exact task and
    # idempotency key, may pass durable_receipt_verified=True. Never expose
    # this as a user-provided field or infer it from receipt syntax.
    if (not isinstance(assignment.durable_receipt, str)
            or not FINGERPRINT.fullmatch(assignment.durable_receipt)
            or durable_receipt_verified is not True):
        return Decision.NOT_DURABLE
    if not isinstance(assignment.idempotency_key, str) or not ID.fullmatch(assignment.idempotency_key):
        return Decision.UNAUTHORIZED
    if not isinstance(assignment.task_id, str) or not ID.fullmatch(assignment.task_id):
        return Decision.UNAUTHORIZED
    if assignment.capability not in permitted_capabilities:
        return Decision.UNAUTHORIZED
    if assignment.paid or assignment.cost_limit_nis != 0 or assignment.irreversible or assignment.private_export:
        return Decision.ACTION_BLOCKED
    if assignment.personal_browser:
        return Decision.ACTION_BLOCKED
    if assignment.device_id == desktop_id and (not assignment.allow_desktop or (assignment.gui and not protected_gui_window)):
        return Decision.ACTION_BLOCKED
    if observation is None:
        return Decision.WAITING_DEVICE
    if assignment.device_id != observation.device_id or assignment.fingerprint != observation.fingerprint:
        return Decision.WRONG_DEVICE
    if not check_observation(observation, secret, now=now):
        return Decision.WAITING_DEVICE
    if not isinstance(lease, ExecutorLease):
        return Decision.BUSY
    if not lease.durable or lease.task_id != assignment.task_id or lease.holder != expected_lease_holder:
        return Decision.BUSY
    if not isinstance(last_fencing_token, int) or isinstance(last_fencing_token, bool):
        return Decision.BUSY
    if lease.not_after <= now or type(lease.fencing_token) is not int or lease.fencing_token < 1 or lease.fencing_token != last_fencing_token:
        return Decision.BUSY
    return Decision.READY


def single_device_no_failover(assignment: Assignment, proposed_device: str) -> bool:
    """Device changes need a new explicit owner instruction, never failover."""
    return isinstance(assignment, Assignment) and proposed_device == assignment.device_id
