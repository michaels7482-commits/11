"""Dani-Din V101 candidate integration: atomic proof and fencing for the EXISTING Store.

Not a standalone daemon, queue, scheduler or permission grant. The privileged
engine adapter must supply an authenticated owner approval and a live STOP
reader. This deliberately cannot enable non-fixture execution on its own.

Designed for the existing V101 tables: missions, jobs, intake_proposals,
intake_outbox, events, enterprise_assignments, approvals. The two additional
tables contain *only* execution proof/fencing metadata in the SAME local DB.
Never use over a network filesystem or synchronize this SQLite DB/WAL.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import hmac
import json
from pathlib import Path
from typing import Callable


class BindingRejected(RuntimeError):
    """No side effect has been authorized by this binder."""


class ReconcileRequired(BindingRejected):
    """A previous claim may have caused a side effect; do not blindly replay."""


SCHEMA = """
CREATE TABLE IF NOT EXISTS sovereign_execution_bindings (
 mission_id TEXT PRIMARY KEY REFERENCES missions(id),
 approval_id TEXT UNIQUE NOT NULL REFERENCES approvals(id),
 device_id TEXT NOT NULL,
 fingerprint TEXT NOT NULL,
 capability TEXT NOT NULL,
 idempotency_key TEXT NOT NULL,
 queue_receipt TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('RUNNING','DONE')),
 holder TEXT NOT NULL,
 fencing_token INTEGER NOT NULL CHECK(fencing_token > 0),
 lease_expires INTEGER NOT NULL,
 artifact_rel TEXT,
 artifact_sha256 TEXT
);
CREATE TABLE IF NOT EXISTS sovereign_execution_fence (
 mission_id TEXT PRIMARY KEY REFERENCES missions(id),
 counter INTEGER NOT NULL CHECK(counter > 0)
);
"""


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False)


def _hex64(value):
    return isinstance(value, str) and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def _source_commit(c, mission_id):
    """Only a persisted QUEUED intake assignment with append-only outbox counts."""
    row = c.execute("""
        SELECT p.id proposal_id,p.status proposal_status,p.assignment_id,
               a.id enterprise_id,a.idempotency_key,a.mission_id,
               m.status mission_status,e.hash event_hash,o.audit_event_id
        FROM intake_proposals p
        JOIN enterprise_assignments a ON a.id=p.assignment_id AND a.mission_id=p.mission_id
        JOIN missions m ON m.id=p.mission_id
        JOIN intake_outbox o ON o.proposal_id=p.id AND o.type='PROPOSAL_QUEUED'
        JOIN events e ON e.id=o.audit_event_id AND e.type='TASK_INTAKE_QUEUED'
        WHERE p.mission_id=? AND p.status='QUEUED' AND p.dispatch_eligible=1 AND a.status='ASSIGNED'
          AND m.status IN ('READY','ACTIVE')
        ORDER BY o.cursor DESC LIMIT 1
    """, (mission_id,)).fetchone()
    if row is None or row['idempotency_key'] != 'intake:' + row['proposal_id'] or not _hex64(row['event_hash']):
        raise BindingRejected('No durable canonical mission/outbox/enterprise binding')
    live_jobs = c.execute("SELECT count(*) FROM jobs WHERE mission_id=? AND status IN ('PENDING','RETRY','RUNNING')", (mission_id,)).fetchone()[0]
    if live_jobs < 1:
        raise BindingRejected('No actionable existing jobs')
    revoked = c.execute("SELECT count(*) FROM jobs j LEFT JOIN sources s ON s.id=j.source_id "
                        "WHERE j.mission_id=? AND (s.id IS NULL OR s.allowed!=1)", (mission_id,)).fetchone()[0]
    if revoked:
        raise BindingRejected('Source authority revoked or missing')
    human = c.execute("SELECT count(*) FROM human_gates WHERE mission_id=? AND status='PENDING'",
                      (mission_id,)).fetchone()[0]
    if human:
        raise BindingRejected('Pending human gate')
    return dict(row)


def compute_receipt(commit, *, device_id, fingerprint, capability):
    """A commitment *bound* to database rows; not a bearer credential."""
    scope = {'mission_id': commit['mission_id'], 'proposal_id': commit['proposal_id'],
             'enterprise_id': commit['enterprise_id'], 'idempotency_key': commit['idempotency_key'],
             'audit_event_id': commit['audit_event_id'], 'event_hash': commit['event_hash'],
             'device_id': device_id, 'fingerprint': fingerprint, 'capability': capability}
    return hashlib.sha256(canonical(scope).encode('utf-8')).hexdigest()


def _stop_check(stop_reader: Callable[[], bool]):
    if not callable(stop_reader):
        raise BindingRejected('Trusted owner STOP reader is required')
    try:
        status = stop_reader()
    except Exception as exc:
        raise BindingRejected('Owner STOP could not be checked') from exc
    if status is not False:
        raise BindingRejected('Owner STOP active or unknown')


@dataclass(frozen=True)
class VerifiedClaim:
    mission_id: str
    holder: str
    fencing_token: int
    lease_expires: int
    receipt: str
    device_id: str
    capability: str


class ExistingQueueBinder:
    """Small synchronous adapter, NEVER an executor or second task ledger."""

    def __init__(self, store):
        self.store = store

    def prepare_schema(self):
        """Run once via the EXISTING migration/writer-lock, never in a claim.

        sqlite3.executescript() issues an implicit COMMIT; running it after
        BEGIN IMMEDIATE would silently destroy the claim's atomicity.
        """
        with self.store.connect() as c:
            c.executescript(SCHEMA)

    def claim(self, assignment, *, approval_id: str, holder: str, now: int,
              observation, device_secret: bytes, stop_reader: Callable[[], bool],
              lease_seconds: int = 45) -> VerifiedClaim:
        # The actual caller must run through the already authenticated owner UI.
        _stop_check(stop_reader)
        if not (isinstance(now, int) and type(now) is int and isinstance(lease_seconds, int)
                and type(lease_seconds) is int and 5 <= lease_seconds <= 120):
            raise BindingRejected('Invalid claim lifetime')
        for value in (approval_id, holder):
            if not isinstance(value, str) or not 1 <= len(value) <= 128 or any(ord(x)<33 for x in value):
                raise BindingRejected('Invalid approval or holder')
        if getattr(assignment, 'paid', True) or getattr(assignment, 'irreversible', True) \
                or getattr(assignment, 'private_export', True) or getattr(assignment, 'gui', True) \
                or getattr(assignment, 'personal_browser', True) or getattr(assignment, 'cost_limit_nis', 1) != 0:
            raise BindingRejected('Privileged or paid action excluded')
        if getattr(assignment, 'owner_granted', False) is not True or getattr(assignment, 'owner', None) != 'master':
            raise BindingRejected('Owner grant missing')
        if getattr(assignment, 'not_after', 0) <= now:
            raise BindingRejected('Assignment expired')
        if not _hex64(getattr(assignment, 'fingerprint', None)) or not _hex64(getattr(assignment, 'durable_receipt', None)):
            raise BindingRejected('Malformed fingerprint or receipt')
        # Fail closed for capabilities until a privileged owner-approved adapter
        # explicitly adds support. No shell, browser or broad file read/write.
        if getattr(assignment, 'capability', None) != 'LOCAL_REPORT_EXPORT':
            raise BindingRejected('Capability not integrated')
        # Validate the existing device HMAC *before* acquiring a durable claim,
        # otherwise one stale/unauthenticated observation could strand a job.
        from danidin.sovereign_dispatch import check_observation
        if (observation is None or assignment.device_id != getattr(observation, 'device_id', None)
                or assignment.fingerprint != getattr(observation, 'fingerprint', None)
                or not check_observation(observation, device_secret, now=now)):
            raise BindingRejected('Current authenticated device observation required')
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')  # cross-process serialized on one local DB
            prior = c.execute('SELECT * FROM sovereign_execution_bindings WHERE mission_id=?', (assignment.task_id,)).fetchone()
            if prior is not None:
                if prior['state'] == 'DONE':
                    raise BindingRejected('ALREADY_DONE')
                # The previous side effect may have happened; no speculative takeover.
                raise ReconcileRequired('Existing running claim requires evidence reconciliation')
            commit = _source_commit(c, assignment.task_id)
            if assignment.idempotency_key != commit['idempotency_key']:
                raise BindingRejected('Idempotency mismatch')
            expected = compute_receipt(commit, device_id=assignment.device_id,
                                       fingerprint=assignment.fingerprint,capability=assignment.capability)
            if not hmac.compare_digest(expected, assignment.durable_receipt):
                raise BindingRejected('Receipt not backed by the canonical queue')
            approval = c.execute('SELECT * FROM approvals WHERE id=?', (approval_id,)).fetchone()
            if approval is None or approval['action_type'] != 'sovereign.dispatch' or approval['status'] != 'APPROVED' or approval['expires_at'] <= now:
                raise BindingRejected('No current authenticated owner approval')
            try:
                approved_scope = json.loads(approval['preview_json'])
            except (ValueError, TypeError) as exc:
                raise BindingRejected('Malformed approval scope') from exc
            scope = {'mission_id': assignment.task_id, 'device_id': assignment.device_id,
                     'fingerprint': assignment.fingerprint, 'capability': assignment.capability,
                     'idempotency_key': assignment.idempotency_key, 'queue_receipt': assignment.durable_receipt}
            if approved_scope != scope:
                raise BindingRejected('Approval scope does not match the committed job')
            # If STOP turns on during DB acquisition, do not commit the claim.
            _stop_check(stop_reader)
            old = c.execute('SELECT counter FROM sovereign_execution_fence WHERE mission_id=?', (assignment.task_id,)).fetchone()
            fence = old['counter'] + 1 if old else 1
            c.execute('INSERT INTO sovereign_execution_fence VALUES(?,?) ON CONFLICT(mission_id) DO UPDATE SET counter=excluded.counter',
                      (assignment.task_id, fence))
            c.execute('''INSERT INTO sovereign_execution_bindings
              (mission_id,approval_id,device_id,fingerprint,capability,idempotency_key,queue_receipt,
               state,holder,fencing_token,lease_expires) VALUES(?,?,?,?,?,?,?,'RUNNING',?,?,?)''',
              (assignment.task_id,approval_id,assignment.device_id,assignment.fingerprint,assignment.capability,
               assignment.idempotency_key,assignment.durable_receipt,holder,fence,now+lease_seconds))
            changed = c.execute("UPDATE approvals SET status='EXECUTING', decided_at=? WHERE id=? AND status='APPROVED'",
                                (now, approval_id)).rowcount
            if changed != 1:
                raise BindingRejected('Concurrent approval change')
        return VerifiedClaim(assignment.task_id,holder,fence,now+lease_seconds,
                             assignment.durable_receipt,assignment.device_id,assignment.capability)

    def verify_and_finish(self, claim: VerifiedClaim, *, export_approval_id: str,
                          output_root: Path, output_file: Path, now: int,
                          stop_reader: Callable[[], bool]):
        """Report a pre-existing exported artifact only; this method never creates it.

        The existing owner-controlled report exporter must perform the write.
        No automatic retry after interrupted work: reconciler must determine
        whether a side effect occurred before any new claim.
        """
        _stop_check(stop_reader)
        if type(now) is not int:
            raise BindingRejected('Invalid finish time')
        raw_root = Path(output_root).absolute()
        raw_file = Path(output_file).absolute()
        # Reject symlinks and junctions at the *unresolved* path: checking the
        # resolved path alone would miss a link that points inside the root.
        base = raw_root.resolve(strict=True)
        path = raw_file.resolve(strict=True)
        if not path.is_file() or not path.is_relative_to(base):
            raise BindingRejected('Artifact outside dedicated export root')
        path_cursor = raw_file
        while True:
            linked = path_cursor.is_symlink() or (
                callable(getattr(path_cursor, 'is_junction', None)) and path_cursor.is_junction())
            if linked:
                raise BindingRejected('Linked output path refused')
            if path_cursor == raw_root:
                break
            if path_cursor == path_cursor.parent:
                raise BindingRejected('Output root mismatch')
            path_cursor = path_cursor.parent
        data = path.read_bytes()
        if len(data) > 20_000_000:
            raise BindingRejected('Artifact too large')
        digest = hashlib.sha256(data).hexdigest()
        _stop_check(stop_reader)
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            row = c.execute('SELECT * FROM sovereign_execution_bindings WHERE mission_id=?', (claim.mission_id,)).fetchone()
            if not row or row['state'] != 'RUNNING' or row['holder'] != claim.holder \
                    or row['fencing_token'] != claim.fencing_token or row['device_id'] != claim.device_id \
                    or row['queue_receipt'] != claim.receipt or row['lease_expires'] <= now:
                raise ReconcileRequired('Fencing claim changed/expired')
            # Cancellation or revocation after the original claim must deny
            # completion; an old export receipt cannot resurrect authority.
            dispatch_approval = c.execute('SELECT status FROM approvals WHERE id=?',
                                          (row['approval_id'],)).fetchone()
            if dispatch_approval is None or dispatch_approval['status'] != 'EXECUTING':
                raise BindingRejected('Owner dispatch approval revoked or not executing')
            # An arbitrary file with the right extension is NOT execution proof.
            # Only the existing Engine.execute_export() can consume a specifically
            # approved report.export action and leave the matching preview.
            exported = c.execute("SELECT * FROM approvals WHERE id=?", (export_approval_id,)).fetchone()
            if exported is None or exported['action_type'] != 'report.export' or exported['status'] != 'EXECUTED':
                raise BindingRejected('Verified existing report.export approval required')
            try:
                preview = json.loads(exported['preview_json'])
            except (TypeError, ValueError) as exc:
                raise BindingRejected('Invalid export evidence') from exc
            relative = str(path.relative_to(base))
            if preview.get('mission_id') != claim.mission_id or preview.get('path') != relative or \
                    not hmac.compare_digest(str(preview.get('sha256')), digest) or \
                    hashlib.sha256(str(preview.get('content','')).encode('utf-8')).hexdigest() != digest:
                raise BindingRejected('Export not bound to approved mission and exact artifact')
            _stop_check(stop_reader)
            n = c.execute("UPDATE sovereign_execution_bindings SET state='DONE', artifact_rel=?,artifact_sha256=? "
                          "WHERE mission_id=? AND state='RUNNING' AND fencing_token=?",
                          (str(path.relative_to(base)),digest,claim.mission_id,claim.fencing_token)).rowcount
            if n != 1:
                raise ReconcileRequired('Claim completion conflict')
            updated_approval = c.execute(
                "UPDATE approvals SET status='EXECUTED' WHERE id=? AND status='EXECUTING'",
                (row['approval_id'],)).rowcount
            if updated_approval != 1:
                raise ReconcileRequired('Owner dispatch approval completion conflict')
        return {'mission_id':claim.mission_id,'artifact_sha256':digest,'artifact_relative_path':str(path.relative_to(base)),
                'fencing_token':claim.fencing_token,'verified_readback':True,'completion_scope':'ONE_ISOLATED_EXPORT'}