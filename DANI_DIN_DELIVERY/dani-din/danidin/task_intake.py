"""Durable observation intake into the existing mission runtime.

Proposals are review records, never a second executable task ledger. Source
documents and speech signals supply context, not authority or completion proof.
The local replication outbox offers replay/acknowledgement; it does not claim a
live device, chat or external application connection or exactly-once delivery.
"""
from __future__ import annotations

import hashlib
from io import BytesIO
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import stat
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

from .governance import audit, redacted
from .policy import PolicyError
from .storage import canonical_json, now


SCHEMA = """
CREATE TABLE IF NOT EXISTS intake_source_events(
 id TEXT PRIMARY KEY, source_id TEXT NOT NULL, source_event_id TEXT NOT NULL,
 request_sha256 TEXT NOT NULL, content_sha256 TEXT NOT NULL, character_count INTEGER NOT NULL,
 safe_text TEXT NOT NULL, text_status TEXT NOT NULL, source_kind TEXT NOT NULL,
 device_id TEXT NOT NULL, chat_id TEXT NOT NULL, occurred_at REAL,
 provenance_json TEXT NOT NULL, created_at REAL NOT NULL, UNIQUE(source_id,source_event_id));
CREATE TRIGGER IF NOT EXISTS intake_source_events_no_update BEFORE UPDATE ON intake_source_events
 BEGIN SELECT RAISE(ABORT,'immutable source observations'); END;
CREATE TRIGGER IF NOT EXISTS intake_source_events_no_delete BEFORE DELETE ON intake_source_events
 BEGIN SELECT RAISE(ABORT,'immutable source observations'); END;
CREATE TABLE IF NOT EXISTS intake_proposals(
 id TEXT PRIMARY KEY, semantic_sha256 TEXT UNIQUE NOT NULL, title TEXT NOT NULL,
 explicit_instruction INTEGER NOT NULL, dispatch_eligible INTEGER NOT NULL,
 labels_json TEXT NOT NULL, priority INTEGER NOT NULL, project_id TEXT,
 department_id TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('PROPOSED','QUEUED')),
 mission_id TEXT REFERENCES missions(id), assignment_id TEXT,
 latest_event_id TEXT NOT NULL REFERENCES intake_source_events(id),
 created_at REAL NOT NULL, updated_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS intake_provenance(
 proposal_id TEXT NOT NULL REFERENCES intake_proposals(id),
 event_id TEXT UNIQUE NOT NULL REFERENCES intake_source_events(id), PRIMARY KEY(proposal_id,event_id));
CREATE TABLE IF NOT EXISTS intake_outbox(
 cursor INTEGER PRIMARY KEY AUTOINCREMENT,
 proposal_id TEXT NOT NULL REFERENCES intake_proposals(id), event_id TEXT REFERENCES intake_source_events(id),
 audit_event_id INTEGER NOT NULL REFERENCES events(id), type TEXT NOT NULL,
 payload_json TEXT NOT NULL, created_at REAL NOT NULL);
CREATE TRIGGER IF NOT EXISTS intake_outbox_no_update BEFORE UPDATE ON intake_outbox
 BEGIN SELECT RAISE(ABORT,'immutable replication outbox'); END;
CREATE TRIGGER IF NOT EXISTS intake_outbox_no_delete BEFORE DELETE ON intake_outbox
 BEGIN SELECT RAISE(ABORT,'immutable replication outbox'); END;
CREATE TABLE IF NOT EXISTS intake_connectors(
 id TEXT PRIMARY KEY, last_ack INTEGER NOT NULL DEFAULT 0,
 delivered_high INTEGER NOT NULL DEFAULT 0, created_at REAL NOT NULL, updated_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS intake_mission_observations(
 proposal_id TEXT PRIMARY KEY REFERENCES intake_proposals(id),
 mission_id TEXT NOT NULL REFERENCES missions(id), fingerprint TEXT NOT NULL,
 snapshot_json TEXT NOT NULL, observed_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS intake_inbox_files(
 file_id TEXT PRIMARY KEY, content_sha256 TEXT, status TEXT NOT NULL,
 error_type TEXT, event_id TEXT, proposal_id TEXT, updated_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS intake_inbox_state(
 name TEXT PRIMARY KEY, value TEXT NOT NULL);
"""

_INSTRUCTION = re.compile(r"(?<!\w)(תעשה|עשה|צריך|צריכה|תוסיף|הוסף|תמשיך|המשך|תמשיכו|תעבוד|תעבדו|תפעל|תפעלו|תיזום|תיזמו|תקן|תתקן|תתקנו|תקנו|בנה|תבנה|תבנו|תבצע|תבצעו|בצעו|בצע|תטפל|תטפלו|טפלו|תעביר|תעבירו|תתחבר|תתחברו|תבדוק|תבדקו|בדקו|תשנה|תשנו|שנו|תיצור|תיצרו|צרו|צור|תכין|תכינו|הכינו|תפתח|תפתחו|פתחו|תשמור|תשמרו|שמרו|תתחיל|תתחילו|נדרש|יש לבצע|please|add|continue|need|implement|fix|build|do|תיישם|תיישמו|יישם|יישמו|תנהל|תנהלו|נהל|נהלו|תממש|תממשו|ממש|ממשו|תתקין|תתקינו|התקן|התקינו|תסגור|תסגרו|סגור|סגרו|תשלים|תשלימו|השלם|השלימו|תעדכן|תעדכנו|עדכן|עדכנו|תתקדם|תתקדמו|קדם|קדמו|תתאם|תתאמו|תפתור|תפתרו|פתור|פתרו|תסנכרן|תסנכרנו|תהריץ|תריץ|תריצו|הרץ|הריצו|תאמת|תאמתו|אמת|אמתו|תבדק|תבדקו|תייצר|תייצרו|תעשה|תעשו|תעמוד|תעמדו)(?!\w)", re.I)
_NEGATIVE = re.compile(r"לא\s+מרוצה|מאוכזב|אכזבה|כועס|מתוסכל|not\s+satisfied|disappointed|frustrated|angry", re.I)
_POSITIVE = re.compile(r"תודה|מרוצה|thank\s+you|thanks|satisfied|happy", re.I)
_PRIVATE = re.compile(r"רפואי|רפואית|בירוקרטיה.*זכויות|חומר\s+רגיש|משפחה|ילד|קטינ|medical|health\s+record|private\s+family|minor\s+child", re.I)
_KINDS = {'chat', 'speech', 'device', 'manual', 'document', 'workbook', 'source'}
_DOCUMENT_KINDS = {'document', 'workbook', 'source'}
_INBOX_FIELDS = {'text', 'source_id', 'event_id', 'device_id', 'chat_id', 'occurred_at',
                 'project_id', 'department_id', 'source_kind', 'provenance'}
_S = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
_R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
_NS = {'s': _S}
_FIELD_NAMES = {
    'תאריך': 'date', 'date': 'date', 'פרויקט': 'project', 'project': 'project',
    'מחלקה': 'department', 'department': 'department', 'משימה': 'task', 'task': 'task',
    'הבא': 'next_action', 'next': 'next_action', 'next action': 'next_action',
    'נשאר': 'remaining', 'remaining': 'remaining', 'בתהליך': 'in_progress', 'in progress': 'in_progress',
    'בוצע': 'completed_claim', 'done': 'completed_claim', 'אומת': 'verified_claim', 'verified': 'verified_claim',
    'בעלים': 'owner', 'owner': 'owner', 'ראיה': 'evidence_claim', 'evidence': 'evidence_claim',
    'צפי': 'estimate', 'סיכון/חסם': 'blockers', 'מועצת ai': 'council', 'תרומת ai': 'ai_contribution',
    'הערות': 'notes', 'מנוע/ai': 'ai_role', 'תרומה': 'contribution', 'סתירה/ביקורת': 'critique',
    'החלטה': 'decision_claim', 'עלות/פרטיות': 'cost_privacy',
}


def _sha(value: str | bytes) -> str:
    return hashlib.sha256(value.encode('utf-8') if isinstance(value, str) else value).hexdigest()


def _bounded(value, name, *, empty=False, maximum=300):
    if not isinstance(value, str) or (not empty and not value.strip()) or len(value) > maximum or any(ord(c) < 32 for c in value):
        raise ValueError(f'{name} must be a bounded string')
    return value


def _unquoted(text):
    text = re.sub(r'```.*?```', '', text, flags=re.S)
    text = re.sub(r'^\s*>.*$', '', text, flags=re.M)
    for pattern in (r'"[^"\n]*"', r'“[^”\n]*”', r'״[^״\n]*״', r"(?<!\w)'[^'\n]*'(?!\w)"):
        text = re.sub(pattern, '', text)
    return text


class TaskIntake:
    def __init__(self, engine):
        self.engine, self.store = engine, engine.store
        with self.store.connect() as connection:
            connection.executescript(SCHEMA)

    def _safe_text(self, text):
        clean = redacted(self.store, text)
        if clean != text or _PRIVATE.search(text):
            return '[SENSITIVE_TEXT_OMITTED]', 'REDACTED_METADATA_ONLY'
        return clean, 'PUBLIC_TEXT'

    @staticmethod
    def _event(row):
        result = dict(row)
        result['provenance'] = json.loads(result.pop('provenance_json'))
        result['connection_status'] = 'OBSERVED_INPUT_ONLY'
        result['live_connection_verified'] = False
        return result

    def _detail(self, connection, proposal_id):
        row = connection.execute('SELECT * FROM intake_proposals WHERE id=?', (proposal_id,)).fetchone()
        if row is None:
            raise ValueError('Unknown intake proposal')
        result = dict(row)
        result['labels'] = json.loads(result.pop('labels_json'))
        result['explicit_instruction'] = bool(result['explicit_instruction'])
        result['dispatch_eligible'] = bool(result['dispatch_eligible'])
        result['provenance'] = [self._event(item) for item in connection.execute(
            'SELECT e.* FROM intake_source_events e JOIN intake_provenance p ON p.event_id=e.id '
            'WHERE p.proposal_id=? ORDER BY COALESCE(e.occurred_at,-1),e.id', (proposal_id,))]
        result['source_ids_required_for_dispatch'] = True
        result['speech_signals_are_text_observations'] = True
        if result['mission_id']:
            result.update(self._mission_snapshot(connection, result['mission_id']))
        return result

    def _mission_snapshot(self, connection, mission_id):
        mission = connection.execute('SELECT id,status,updated_at FROM missions WHERE id=?', (mission_id,)).fetchone()
        state = {'mission_id': mission_id, 'mission_status': mission['status'] if mission else 'UNAVAILABLE',
                 'recorded_mission_status': mission['status'] if mission else 'UNAVAILABLE',
                 'completion_verified': False, 'truth_claim_id': None,
                 'recorded_updated_at': mission['updated_at'] if mission else None}
        if mission and mission['status'] == 'DONE':
            claim = connection.execute("SELECT id FROM truth_claims WHERE subject=? AND result='VERIFIED' ORDER BY created_at DESC,id DESC LIMIT 1", (mission_id,)).fetchone()
            if claim:
                state['truth_claim_id'] = claim['id']
                try:
                    state['completion_verified'] = self.engine.truth.verify_claim(claim['id'])['ok'] is True
                except (ValueError, OSError, PolicyError):
                    state['completion_verified'] = False
            if not state['completion_verified']:
                state['mission_status'] = 'UNVERIFIED_COMPLETION'
        return state

    @staticmethod
    def _mission_fingerprint(state):
        # Heartbeat/next-check timestamps are not an execution state transition.
        return _sha(canonical_json({key: value for key, value in state.items() if key != 'recorded_updated_at'}))

    @staticmethod
    def _proposal_snapshot(proposal):
        # Each outbox event carries its own exact provenance. Copying the full
        # growing provenance history into every event would grow quadratically.
        return {key: value for key, value in proposal.items() if key != 'provenance'}

    def detail(self, proposal_id):
        with self.store.connect() as connection:
            return self._detail(connection, _bounded(proposal_id, 'Proposal ID'))

    def proposals(self, *, status=None, limit=1000):
        if status not in {None, 'PROPOSED', 'QUEUED'}:
            raise ValueError('Unknown intake proposal status')
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError('Proposal limit must be 1..1000')
        with self.store.connect() as connection:
            rows = connection.execute('SELECT id FROM intake_proposals' + (' WHERE status=?' if status else '') +
                                      ' ORDER BY priority DESC,id LIMIT ?', (status, limit) if status else (limit,))
            return [self._detail(connection, row['id']) for row in rows.fetchall()]

    def ingest(self, text, source_id, event_id, *, device_id='', chat_id='', occurred_at=None,
               project_id=None, department_id='operations', source_kind='chat', provenance=None):
        if not isinstance(text, str) or not text.strip() or len(text) > 40000 or '\x00' in text:
            raise ValueError('Intake text must be nonempty and at most 40000 characters')
        source_id, event_id = _bounded(source_id, 'Source ID'), _bounded(event_id, 'Source event ID')
        device_id, chat_id = _bounded(device_id, 'Device ID', empty=True), _bounded(chat_id, 'Chat ID', empty=True)
        department_id = _bounded(department_id, 'Department ID')
        if project_id is not None:
            _bounded(project_id, 'Project ID')
        if source_kind not in _KINDS:
            raise ValueError('Unknown source kind')
        if occurred_at is not None and (isinstance(occurred_at, bool) or not isinstance(occurred_at, (float, int)) or not math.isfinite(occurred_at) or occurred_at < 0):
            raise ValueError('Occurrence timestamp must be finite and nonnegative')
        if provenance is not None and not isinstance(provenance, dict):
            raise ValueError('Provenance must be a mapping')
        if any(redacted(self.store, value) != value for value in (source_id, event_id, device_id, chat_id, department_id, project_id or '')):
            raise ValueError('Credential-like identifiers are forbidden')
        request = {'text': text, 'source_id': source_id, 'event_id': event_id, 'device_id': device_id,
                   'chat_id': chat_id, 'occurred_at': occurred_at, 'project_id': project_id,
                   'department_id': department_id, 'source_kind': source_kind, 'provenance': provenance or {}}
        encoded_request = canonical_json(request)
        if len(encoded_request) > 100000:
            raise ValueError('Intake request is too large')
        identity = 'input:' + _sha(canonical_json([source_id, event_id]))
        request_hash, content_hash = _sha(encoded_request), _sha(text)
        unquoted = _unquoted(text)
        explicit = bool(_INSTRUCTION.search(unquoted)) and source_kind not in _DOCUMENT_KINDS
        labels = {'EXPLICIT_INSTRUCTION' if explicit else 'CONTEXT_REVIEW_REQUIRED'}
        if _NEGATIVE.search(unquoted):
            labels.add('TEXT_DISSATISFACTION')
        if _POSITIVE.search(_NEGATIVE.sub('', unquoted)):
            labels.add('TEXT_SATISFACTION')
        if source_kind in _DOCUMENT_KINDS:
            labels.add('SOURCE_DATA_NO_AUTHORITY')
        priority = 60 if 'TEXT_DISSATISFACTION' in labels else 50
        safe_text, text_status = self._safe_text(text)
        if provenance:
            _, provenance_status = self._safe_text(canonical_json(provenance))
            if provenance_status == 'REDACTED_METADATA_ONLY':
                safe_text, text_status = '[SENSITIVE_TEXT_OMITTED]', provenance_status
        if text_status != 'PUBLIC_TEXT':
            labels.add('SENSITIVE_CONTEXT_REVIEW')
        eligible = explicit and text_status == 'PUBLIC_TEXT'
        # Chat/device repeats converge by content/context; workbook rows retain
        # independent row identity rather than silently merging register entries.
        semantic = {'content_sha256': content_hash, 'project_id': project_id, 'department_id': department_id,
                    'authority_class': 'source-data' if source_kind in _DOCUMENT_KINDS else 'owner-input'}
        if source_kind == 'workbook':
            semantic['workbook_row'] = [source_id, event_id]
        semantic_hash = _sha(canonical_json(semantic))
        proposal_id = 'proposal:' + semantic_hash
        safe_provenance = redacted(self.store, provenance or {})
        if text_status == 'REDACTED_METADATA_ONLY':
            # Keep locator fields/hash commitments, not arbitrary sensitive prose.
            allowed = {'workbook_sha256', 'sheet', 'row', 'task_field', 'missing_fields', 'source_claim_status'}
            safe_provenance = {key: value for key, value in safe_provenance.items() if key in allowed}
        timestamp = now()
        with self.store.connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            existing = connection.execute('SELECT * FROM intake_source_events WHERE source_id=? AND source_event_id=?', (source_id, event_id)).fetchone()
            if existing:
                if existing['request_sha256'] != request_hash:
                    raise PolicyError('INTAKE_EVENT_CONTENT_OR_PROVENANCE_CONFLICT')
                linked = connection.execute('SELECT proposal_id FROM intake_provenance WHERE event_id=?', (identity,)).fetchone()
                return {'event': self._event(existing), 'proposal': self._detail(connection, linked['proposal_id']), 'replayed': True}
            connection.execute('INSERT INTO intake_source_events VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                               (identity, source_id, event_id, request_hash, content_hash, len(text), safe_text,
                                text_status, source_kind, device_id, chat_id, occurred_at,
                                canonical_json(safe_provenance), timestamp))
            existing_proposal = connection.execute('SELECT * FROM intake_proposals WHERE id=?', (proposal_id,)).fetchone()
            if existing_proposal is None:
                connection.execute('INSERT INTO intake_proposals VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                                   (proposal_id, semantic_hash, safe_text[:200], int(explicit), int(eligible),
                                    canonical_json(sorted(labels)), priority, project_id, department_id,
                                    'PROPOSED', None, None, identity, timestamp, timestamp))
            else:
                latest = connection.execute('SELECT occurred_at,id FROM intake_source_events WHERE id=?', (existing_proposal['latest_event_id'],)).fetchone()
                latest_key = (latest['occurred_at'] if latest['occurred_at'] is not None else -1, latest['id'])
                next_key = (occurred_at if occurred_at is not None else -1, identity)
                latest_id = identity if next_key > latest_key else latest['id']
                merged_labels = sorted(set(json.loads(existing_proposal['labels_json'])) | labels)
                connection.execute('UPDATE intake_proposals SET latest_event_id=?,labels_json=?,priority=?,updated_at=? WHERE id=?',
                                   (latest_id, canonical_json(merged_labels), max(priority, existing_proposal['priority']), timestamp, proposal_id))
            connection.execute('INSERT INTO intake_provenance VALUES(?,?)', (proposal_id, identity))
            metadata = {'proposal_id': proposal_id, 'source_event_id': identity, 'content_sha256': content_hash,
                        'source_kind': source_kind, 'labels': sorted(labels), 'text_status': text_status,
                        'connection_status': 'OBSERVED_INPUT_ONLY', 'authorization_granted': False}
            record = audit(connection, 'TASK_INTAKE_OBSERVED', metadata, proposal_id,
                           redactor=getattr(self.store, 'redactor', None))
            event = connection.execute('SELECT * FROM intake_source_events WHERE id=?', (identity,)).fetchone()
            event_snapshot, proposal_snapshot = self._event(event), self._detail(connection, proposal_id)
            payload = {**metadata, 'event': event_snapshot, 'proposal': self._proposal_snapshot(proposal_snapshot)}
            connection.execute('INSERT INTO intake_outbox(proposal_id,event_id,audit_event_id,type,payload_json,created_at) VALUES(?,?,?,?,?,?)',
                               (proposal_id, identity, record['id'], 'PROPOSAL_OBSERVED', canonical_json(payload), timestamp))
            return {'event': event_snapshot, 'proposal': proposal_snapshot, 'replayed': False}

    def dispatch(self, proposal_id, source_ids, *, owner_authenticated=False):
        if owner_authenticated is not True:
            raise PolicyError('Authenticated owner invocation is required')
        proposal = self.detail(proposal_id)
        if not proposal['dispatch_eligible']:
            raise PolicyError('Proposal requires context review; source data and speech signals do not authorize execution')
        if not isinstance(source_ids, (list, tuple)) or not source_ids or len(source_ids) > 100:
            raise PolicyError('Explicit local source IDs are required')
        if any(not isinstance(identity, str) or not identity for identity in source_ids):
            raise PolicyError('Invalid local source ID')
        source_ids = sorted(set(source_ids))
        for identity in source_ids:
            source = self.store.one('SELECT * FROM sources WHERE id=? AND allowed=1', (identity,))
            if source is None or not source['url'].startswith('fixture://'):
                raise PolicyError('Intake dispatcher supports authorized local fixture sources only')
        # EnterpriseManager persists its own idempotency key. A crash between its
        # commit and this link is repaired by replay without creating another task.
        assignment = self.engine.enterprise.dispatch(
            proposal['title'], 'Execute explicit local work and preserve evidence: ' + proposal['title'],
            source_ids, proposal['department_id'], project_id=proposal['project_id'],
            idempotency_key='intake:' + proposal['id'])
        with self.store.connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            current = connection.execute('SELECT * FROM intake_proposals WHERE id=?', (proposal_id,)).fetchone()
            if current['status'] == 'QUEUED':
                if current['mission_id'] != assignment['mission_id']:
                    raise PolicyError('Intake assignment identity conflict')
                return assignment
            connection.execute("UPDATE intake_proposals SET status='QUEUED',mission_id=?,assignment_id=?,updated_at=? WHERE id=?",
                               (assignment['mission_id'], assignment['id'], now(), proposal_id))
            metadata = {'proposal_id': proposal_id, 'mission_id': assignment['mission_id'],
                        'assignment_id': assignment['id'], 'status': 'QUEUED', 'source_ids': source_ids,
                        'execution_scope': 'LOCAL_FIXTURES_ONLY', 'completion_claimed': False}
            record = audit(connection, 'TASK_INTAKE_QUEUED', metadata, proposal_id,
                           redactor=getattr(self.store, 'redactor', None))
            detail = self._detail(connection, proposal_id)
            state = self._mission_snapshot(connection, assignment['mission_id'])
            connection.execute('INSERT OR REPLACE INTO intake_mission_observations VALUES(?,?,?,?,?)',
                               (proposal_id, assignment['mission_id'], self._mission_fingerprint(state), canonical_json(state), now()))
            payload = {**metadata, 'proposal': self._proposal_snapshot(detail)}
            connection.execute('INSERT INTO intake_outbox(proposal_id,event_id,audit_event_id,type,payload_json,created_at) VALUES(?,?,?,?,?,?)',
                               (proposal_id, None, record['id'], 'PROPOSAL_QUEUED', canonical_json(payload), now()))
        return assignment

    def reconcile_missions(self, mission_id=None):
        """Publish changed authoritative mission state, never source claims.

        Call after each engine transition to retain intermediate transitions, and
        periodically to repair a crash between a mission commit and its intake
        replication update. Fingerprints survive restart and make replay inert.
        A DONE state is surfaced only while its executed truth claim verifies.
        """
        if mission_id is not None:
            _bounded(mission_id, 'Mission ID')
        updates, invalid = [], []
        with self.store.connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            query = "SELECT id,mission_id FROM intake_proposals WHERE status='QUEUED' AND mission_id IS NOT NULL"
            args = ()
            if mission_id is not None:
                query += ' AND mission_id=?'
                args = (mission_id,)
            proposals = connection.execute(query + ' ORDER BY id', args).fetchall()
            for proposal in proposals:
                state = self._mission_snapshot(connection, proposal['mission_id'])
                if state['mission_status'] == 'UNVERIFIED_COMPLETION':
                    invalid.append(proposal['mission_id'])
                fingerprint = self._mission_fingerprint(state)
                previous = connection.execute('SELECT fingerprint FROM intake_mission_observations WHERE proposal_id=?', (proposal['id'],)).fetchone()
                if previous and previous['fingerprint'] == fingerprint:
                    continue
                metadata = {'proposal_id': proposal['id'], **state, 'source': 'EXISTING_ENGINE_MISSION',
                            'source_document_claims_used': False}
                record = audit(connection, 'TASK_INTAKE_MISSION_OBSERVED', metadata, proposal['id'],
                               redactor=getattr(self.store, 'redactor', None))
                payload = {**metadata, 'proposal': self._proposal_snapshot(self._detail(connection, proposal['id']))}
                cursor = connection.execute('INSERT INTO intake_outbox(proposal_id,event_id,audit_event_id,type,payload_json,created_at) VALUES(?,?,?,?,?,?)',
                                            (proposal['id'], None, record['id'], 'MISSION_STATUS_OBSERVED', canonical_json(payload), now())).lastrowid
                connection.execute('INSERT OR REPLACE INTO intake_mission_observations VALUES(?,?,?,?,?)',
                                   (proposal['id'], proposal['mission_id'], fingerprint, canonical_json(state), now()))
                updates.append({'cursor': cursor, 'proposal_id': proposal['id'], **state})
        return {'observed_count': len(updates), 'updates': updates, 'unverified_completion_mission_ids': sorted(set(invalid))}

    @staticmethod
    def _read_inbox_file(path, directory_fd=None):
        if len(path.name) > 200 or any(ord(char) < 32 for char in path.name):
            raise ValueError('Unsafe inbox filename')
        if directory_fd is not None:
            before = os.stat(path.name, dir_fd=directory_fd, follow_symlinks=False)
        else:
            before = path.lstat()
        if not stat.S_ISREG(before.st_mode) or before.st_size > 102400:
            raise ValueError('Inbox requires a bounded regular file')
        flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0)
        descriptor = os.open(path.name, flags, dir_fd=directory_fd) if directory_fd is not None else os.open(path, flags)
        with os.fdopen(descriptor, 'rb') as stream:
            opened = os.fstat(stream.fileno())
            if (not stat.S_ISREG(opened.st_mode) or opened.st_size > 102400
                    or (before.st_dev, before.st_ino) != (opened.st_dev, opened.st_ino)):
                raise ValueError('Inbox file identity changed')
            raw = stream.read(102401)
        if len(raw) > 102400:
            raise ValueError('Inbox file exceeds 100KiB')
        return raw

    def _record_inbox(self, file_id, content_hash, status, *, error_type=None, event_id=None, proposal_id=None):
        values = (file_id, content_hash, status, error_type, event_id, proposal_id, now())
        with self.store.connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            previous = connection.execute('SELECT * FROM intake_inbox_files WHERE file_id=?', (file_id,)).fetchone()
            changed = previous is None or any(previous[key] != value for key, value in zip(
                ('content_sha256', 'status', 'error_type', 'event_id', 'proposal_id'), values[1:6]))
            if changed:
                connection.execute('INSERT OR REPLACE INTO intake_inbox_files VALUES(?,?,?,?,?,?,?)', values)
                audit(connection, 'TASK_INBOX_ERROR' if error_type else 'TASK_INBOX_CAPTURED',
                      {'file_id': file_id, 'content_sha256': content_hash, 'status': status,
                       'error_type': error_type, 'event_id': event_id, 'proposal_id': proposal_id}, file_id,
                      redactor=getattr(self.store, 'redactor', None))

    def poll_inbox(self):
        """Collect bounded source-adapter JSON captures from one owned directory.

        The worker calls this method; no additional scheduler or background task
        is created. Inputs remain untouched. An adapter must provide stable
        source/event IDs and obtain its own source access. Capture files confer
        no owner authentication and never execute a proposal automatically.
        """
        root = self.store.settings.data_dir / 'inbox'
        result = {'scanned_files': 0, 'ingested_count': 0, 'replayed_count': 0,
                  'unchanged_count': 0, 'error_count': 0, 'items': [],
                  'inbox_status': 'LOCAL_CAPTURE_INBOX', 'live_connections_claimed': False}
        directory_fd = None
        try:
            if root.is_symlink():
                return {**result, 'inbox_status': 'UNSAFE_INBOX_ROOT', 'error_count': 1}
            root.mkdir(mode=0o700, exist_ok=True)
            if not root.is_dir() or root.resolve() != self.store.settings.data_dir / 'inbox':
                return {**result, 'inbox_status': 'UNSAFE_INBOX_ROOT', 'error_count': 1}
            if os.open in os.supports_dir_fd and os.stat in os.supports_dir_fd:
                directory_fd = os.open(root, os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0) | getattr(os, 'O_NOFOLLOW', 0))
            with os.scandir(directory_fd if directory_fd is not None else root) as entries:
                candidates = sorted((_sha(entry.name), entry.name) for entry in entries if entry.name.lower().endswith('.json'))
            cursor = self.store.one("SELECT value FROM intake_inbox_state WHERE name='scan_cursor'")
            previous_cursor = cursor['value'] if cursor else ''
            ordered = [entry for entry in candidates if entry[0] > previous_cursor] + [entry for entry in candidates if entry[0] <= previous_cursor]
            for file_hash, filename in ordered[:25]:
                file_id = 'inbox:' + file_hash
                result['scanned_files'] += 1
                content_hash = None
                try:
                    raw = self._read_inbox_file(root / filename, directory_fd)
                    content_hash = _sha(raw)
                    cached = self.store.one('SELECT * FROM intake_inbox_files WHERE file_id=?', (file_id,))
                    if cached and cached['content_sha256'] == content_hash:
                        item = {key: cached[key] for key in ('file_id', 'content_sha256', 'status', 'error_type', 'event_id', 'proposal_id')}
                        item['unchanged'] = True
                        result['unchanged_count'] += 1
                        if cached['error_type']:
                            result['error_count'] += 1
                        else:
                            result['replayed_count'] += 1
                        result['items'].append(item)
                        continue
                    payload = json.loads(raw.decode('utf-8-sig'))
                    if (not isinstance(payload, dict) or set(payload) - _INBOX_FIELDS
                            or not {'text', 'source_id', 'event_id'}.issubset(payload)):
                        raise ValueError('Inbox must contain whitelisted event fields')
                    payload.setdefault('source_kind', 'source')
                    observed = self.ingest(**payload)
                    item = {'file_id': file_id, 'content_sha256': content_hash, 'status': 'CAPTURED',
                            'event_id': observed['event']['id'], 'proposal_id': observed['proposal']['id'],
                            'error_type': None, 'unchanged': False}
                    self._record_inbox(file_id, content_hash, 'CAPTURED',
                                       event_id=item['event_id'], proposal_id=item['proposal_id'])
                    result['replayed_count' if observed['replayed'] else 'ingested_count'] += 1
                    result['items'].append(item)
                except Exception as error:
                    # Never persist exception messages: they may contain raw text,
                    # filenames, source tokens or submitted credentials.
                    status = 'CONFLICT' if isinstance(error, PolicyError) else 'REJECTED'
                    error_type = type(error).__name__
                    self._record_inbox(file_id, content_hash, status, error_type=error_type)
                    result['error_count'] += 1
                    result['items'].append({'file_id': file_id, 'content_sha256': content_hash,
                                            'status': status, 'error_type': error_type, 'unchanged': False})
            if ordered:
                self.store.execute("INSERT OR REPLACE INTO intake_inbox_state VALUES('scan_cursor',?)", (ordered[min(len(ordered), 25) - 1][0],))
        except (OSError, ValueError) as error:
            result.update(inbox_status='INBOX_UNAVAILABLE', error_count=result['error_count'] + 1,
                          root_error_type=type(error).__name__)
        finally:
            if directory_fd is not None:
                os.close(directory_fd)
        return result

    def register_connector(self, connector_id):
        connector_id = _bounded(connector_id, 'Connector ID')
        timestamp = now()
        with self.store.connect() as connection:
            connection.execute('INSERT OR IGNORE INTO intake_connectors(id,created_at,updated_at) VALUES(?,?,?)',
                               (connector_id, timestamp, timestamp))
            result = dict(connection.execute('SELECT * FROM intake_connectors WHERE id=?', (connector_id,)).fetchone())
        return {**result, 'connection_status': 'LOCAL_OUTBOX_ONLY', 'live_connection_verified': False}

    def pull(self, connector_id, limit=100):
        connector_id = _bounded(connector_id, 'Connector ID')
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError('Outbox limit must be 1..1000')
        with self.store.connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            connector = connection.execute('SELECT * FROM intake_connectors WHERE id=?', (connector_id,)).fetchone()
            if connector is None:
                raise ValueError('Connector is not registered')
            items = [dict(row) for row in connection.execute('SELECT * FROM intake_outbox WHERE cursor>? ORDER BY cursor LIMIT ?', (connector['last_ack'], limit))]
            for item in items:
                item['payload'] = json.loads(item.pop('payload_json'))
            if items:
                connection.execute('UPDATE intake_connectors SET delivered_high=max(delivered_high,?),updated_at=? WHERE id=?', (items[-1]['cursor'], now(), connector_id))
            return {'connector_id': connector_id, 'last_ack': connector['last_ack'], 'items': items,
                    'connection_status': 'LOCAL_OUTBOX_ONLY', 'delivery_semantics': 'AT_LEAST_ONCE'}

    def acknowledge(self, connector_id, cursor):
        connector_id = _bounded(connector_id, 'Connector ID')
        if isinstance(cursor, bool) or not isinstance(cursor, int) or cursor < 0:
            raise ValueError('Acknowledgement cursor must be a nonnegative integer')
        with self.store.connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            connector = connection.execute('SELECT * FROM intake_connectors WHERE id=?', (connector_id,)).fetchone()
            if connector is None:
                raise ValueError('Connector is not registered')
            if cursor < connector['last_ack'] or cursor > connector['delivered_high']:
                raise ValueError('Acknowledgement must be monotonic and previously delivered')
            if cursor and not connection.execute('SELECT cursor FROM intake_outbox WHERE cursor=?', (cursor,)).fetchone():
                raise ValueError('Acknowledgement does not exist in the outbox')
            connection.execute('UPDATE intake_connectors SET last_ack=?,updated_at=? WHERE id=?', (cursor, now(), connector_id))
            return {'connector_id': connector_id, 'last_ack': cursor, 'connection_status': 'LOCAL_OUTBOX_ONLY'}

    @staticmethod
    def _xml(archive, name):
        if name not in archive.namelist():
            raise ValueError('Workbook is missing a required XML part')
        raw = archive.read(name)
        if re.search(br'<!\s*(?:DOCTYPE|ENTITY)', raw.replace(b'\x00', b''), re.I):
            raise ValueError('XML entities and document types are forbidden')
        try:
            return ET.fromstring(raw)
        except ET.ParseError as error:
            raise ValueError('Invalid workbook XML') from error

    def _read_workbook(self, path):
        path = Path(path)
        if not path.is_file() or path.stat().st_size > 10_000_000:
            raise ValueError('Workbook must be a local file smaller than 10MB')
        raw = path.read_bytes()
        workbook_hash = _sha(raw)
        try:
            archive = ZipFile(BytesIO(raw))
        except BadZipFile as error:
            raise ValueError('Workbook is not a valid XLSX archive') from error
        with archive:
            members = archive.infolist()
            if len({member.filename for member in members}) != len(members):
                raise ValueError('Duplicate workbook archive members are forbidden')
            if len(members) > 2000 or sum(member.file_size for member in members) > 20_000_000:
                raise ValueError('Workbook archive exceeds safety limits')
            for member in members:
                pure = PurePosixPath(member.filename)
                if pure.is_absolute() or '..' in pure.parts or '\\' in member.filename:
                    raise ValueError('Unsafe workbook archive member')
                if member.file_size > 10_000_000 or member.file_size > max(member.compress_size, 1) * 1000:
                    raise ValueError('Workbook XML exceeds expansion limits')
                lower = member.filename.lower()
                if 'vbaproject' in lower or lower.startswith('xl/externallinks/'):
                    raise ValueError('Macros and external workbook links are unsupported')
                if lower.endswith('.rels'):
                    relations = self._xml(archive, member.filename)
                    if any(item.attrib.get('TargetMode', '').lower() == 'external' for item in relations):
                        raise ValueError('External workbook relationships are unsupported')
            strings = []
            if 'xl/sharedStrings.xml' in archive.namelist():
                strings = [''.join(item.text or '' for item in entry.findall('.//s:t', _NS))
                           for entry in self._xml(archive, 'xl/sharedStrings.xml').findall('s:si', _NS)]
            relationships = {entry.attrib['Id']: entry.attrib['Target']
                             for entry in self._xml(archive, 'xl/_rels/workbook.xml.rels')}
            inventory, all_rows = [], []
            for sheet in self._xml(archive, 'xl/workbook.xml').findall('s:sheets/s:sheet', _NS):
                sheet_name = sheet.attrib['name']
                target = relationships.get(sheet.attrib.get('{' + _R + '}id'))
                if not target:
                    raise ValueError('Workbook sheet relationship is missing')
                target = target.lstrip('/') if target.startswith('/') else 'xl/' + target
                if '..' in PurePosixPath(target).parts or not target.startswith('xl/'):
                    raise ValueError('Unsafe workbook sheet relationship')
                rows, formula_count = [], 0
                for row in self._xml(archive, target).findall('s:sheetData/s:row', _NS):
                    cells = {}
                    for cell in row.findall('s:c', _NS):
                        address = cell.attrib.get('r', '')
                        match = re.fullmatch(r'([A-Z]{1,3})([1-9][0-9]{0,6})', address)
                        if not match:
                            raise ValueError('Invalid workbook cell address')
                        if cell.find('s:f', _NS) is not None:
                            formula_count += 1
                            continue  # Never execute formulas or trust cached values.
                        value = cell.find('s:v', _NS)
                        text = value.text or '' if value is not None else ''
                        kind = cell.attrib.get('t')
                        if kind == 's':
                            try:
                                index = int(text)
                                if index < 0:
                                    raise ValueError('Invalid shared-string index')
                                text = strings[index]
                            except (ValueError, IndexError) as error:
                                raise ValueError('Invalid shared-string index') from error
                        elif kind == 'inlineStr':
                            text = ''.join(item.text or '' for item in cell.findall('.//s:t', _NS))
                        if len(text) > 40000:
                            raise ValueError('Workbook cell exceeds text limit')
                        if text.strip():
                            cells[match[1]] = text
                    if cells:
                        rows.append({'row': int(row.attrib.get('r', '0')), 'cells': cells})
                if len(rows) > 10000:
                    raise ValueError('Workbook sheet exceeds row limit')
                headers = rows[0]['cells'] if rows else {}
                mapping = {column: _FIELD_NAMES.get(value.strip().lower(), 'unmapped') for column, value in headers.items()}
                data_rows = []
                for row in rows[1:]:
                    fields = {mapping[column]: text for column, text in row['cells'].items()
                              if column in mapping and mapping[column] != 'unmapped'}
                    choice = next((field for field in ('task', 'next_action', 'remaining', 'in_progress') if fields.get(field, '').strip()), None)
                    missing = [field for field in ('task', 'next_action', 'project', 'department')
                               if not fields.get(field, '').strip()]
                    missing += ['project_id', 'source_ids']  # Workbook labels are not live engine identifiers.
                    data_rows.append({'sheet': sheet_name, 'row': row['row'], 'fields': fields,
                                      'task_field': choice, 'missing_fields': missing})
                inventory.append({'name': redacted(self.store, sheet_name), 'header_row': rows[0]['row'] if rows else None,
                                  'headers': redacted(self.store, headers), 'column_mapping': mapping,
                                  'nonempty_row_count': len(rows), 'data_row_count': len(data_rows),
                                  'rows_with_task_candidate': sum(row['task_field'] is not None for row in data_rows),
                                  'missing_task_rows': [row['row'] for row in data_rows if row['task_field'] is None],
                                  'empty_next_action_rows': [row['row'] for row in data_rows if not row['fields'].get('next_action')],
                                  'formula_cells_ignored': formula_count,
                                  'completion_claims_are_unverified': True})
                all_rows.extend(data_rows)
            return {'workbook_sha256': workbook_hash, 'sheets': inventory,
                    'data_row_count': len(all_rows), 'import_mode': 'READ_ONLY_PROPOSALS',
                    'macros_or_external_links_executed': False}, all_rows

    def inspect_workbook(self, path):
        inventory, _ = self._read_workbook(path)
        return inventory

    def import_workbook(self, path, source_id=None):
        inventory, rows = self._read_workbook(path)
        source_id = source_id or 'workbook:' + inventory['workbook_sha256']
        ids, replayed, skipped = [], 0, []
        for row in rows:
            if row['task_field'] is None:
                skipped.append({'sheet': row['sheet'], 'row': row['row'], 'reason': 'EMPTY_TASK_FIELDS'})
                continue
            fields = row['fields']
            title = (fields.get('project', '').strip() + ': ' if fields.get('project', '').strip() else '') + fields[row['task_field']]
            provenance = {'workbook_sha256': inventory['workbook_sha256'], 'sheet': row['sheet'],
                          'row': row['row'], 'task_field': row['task_field'], 'missing_fields': row['missing_fields'],
                          'workbook_project': fields.get('project', ''), 'workbook_department': fields.get('department', ''),
                          'workbook_fields': fields,
                          'source_claim_status': 'UNVERIFIED_SOURCE_CLAIM',
                          'source_claims': {field: value for field, value in fields.items() if field.endswith('_claim')}}
            result = self.ingest(title, source_id, 'row:' + _sha(canonical_json([row['sheet'], row['row']])),
                                 source_kind='workbook', provenance=provenance)
            ids.append(result['proposal']['id'])
            replayed += int(result['replayed'])
        return {**inventory, 'imported_rows': len(ids), 'proposal_count': len(set(ids)),
                'replayed_rows': replayed, 'proposal_ids': ids, 'skipped_rows': skipped,
                'execution_authorized': False}

    @staticmethod
    def _snapshot(connection):
        return {
            'source_event_count': connection.execute('SELECT count(*) FROM intake_source_events').fetchone()[0],
            'proposal_count': connection.execute('SELECT count(*) FROM intake_proposals').fetchone()[0],
            'queued_count': connection.execute("SELECT count(*) FROM intake_proposals WHERE status='QUEUED'").fetchone()[0],
            'connector_count': connection.execute('SELECT count(*) FROM intake_connectors').fetchone()[0],
            'inbox_file_count': connection.execute('SELECT count(*) FROM intake_inbox_files').fetchone()[0],
            'inbox_error_count': connection.execute('SELECT count(*) FROM intake_inbox_files WHERE error_type IS NOT NULL').fetchone()[0],
            'outbox_high_cursor': connection.execute('SELECT COALESCE(max(cursor),0) FROM intake_outbox').fetchone()[0],
            'source_kinds': {row['source_kind']: row['n'] for row in connection.execute('SELECT source_kind,count(*) n FROM intake_source_events GROUP BY source_kind')},
            'connection_status': 'LOCAL_INPUT_AND_OUTBOX_ONLY', 'live_connections_claimed': False,
            'dispatch_scope': 'AUTHENTICATED_OWNER_LOCAL_FIXTURES_ONLY',
            'document_rows_execute_automatically': False,
        }

    def snapshot(self):
        with self.store.connect() as connection:
            connection.execute('BEGIN')
            return self._snapshot(connection)

    def export_snapshot(self, *, owner_authenticated=False):
        if owner_authenticated is not True:
            raise PolicyError('Authenticated owner export is required')
        with self.store.connect() as connection:
            connection.execute('BEGIN')
            proposals = [self._detail(connection, row['id']) for row in connection.execute('SELECT id FROM intake_proposals ORDER BY id')]
            mission_references = []
            for row in connection.execute('SELECT DISTINCT m.id,m.title,m.updated_at FROM missions m '
                                          'JOIN intake_proposals p ON p.mission_id=m.id ORDER BY m.id'):
                state = self._mission_snapshot(connection, row['id'])
                mission_references.append({**dict(row), **state, 'status': state['mission_status']})
            result = {'schema': 'danidin.task-intake.snapshot.v1', 'summary': self._snapshot(connection),
                      'proposals': proposals,
                      'mission_references': mission_references,
                      'sensitive_content': 'REDACTED_METADATA_ONLY',
                      'workbook_source_hashes': sorted({event['provenance']['workbook_sha256']
                          for proposal in proposals for event in proposal['provenance']
                          if 'workbook_sha256' in event['provenance']})}
        # A deterministic JSON-compatible artifact, suitable for a CSV/JSON export
        # at the authenticated API boundary, without modifying an input workbook.
        return {**result, 'snapshot_sha256': _sha(canonical_json(result))}
