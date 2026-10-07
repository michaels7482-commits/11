"""Durable coverage and recurring-failure contracts, separate from the job ledger."""
from __future__ import annotations

from contextlib import nullcontext
from dataclasses import dataclass, field
from enum import Enum
import hashlib
import json
from typing import Iterable

from .policy import safe_path
from .storage import canonical_json


class SurfaceState(str, Enum):
    PASS = 'PASS'
    OPEN = 'OPEN'
    IN_PROGRESS = 'IN_PROGRESS'
    WAITING = 'WAITING'
    HISTORY = 'HISTORY_NO_AUTHORITY'


def _text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{label} must be nonempty text')
    return value


@dataclass(frozen=True)
class CoverageSurface:
    name: str
    state: SurfaceState
    evidence: tuple[str, ...] = ()
    next_action: str = ''

    def __post_init__(self):
        _text(self.name, 'Surface name')
        object.__setattr__(self, 'state', SurfaceState(self.state))
        if isinstance(self.evidence, str):
            raise ValueError('Evidence must be a collection of references')
        refs = tuple(dict.fromkeys(_text(ref, 'Evidence reference') for ref in self.evidence))
        object.__setattr__(self, 'evidence', refs)
        if not isinstance(self.next_action, str):
            raise ValueError('Next action must be text')


SCHEMA = """
CREATE TABLE IF NOT EXISTS marathon_surfaces(
 name TEXT PRIMARY KEY, state TEXT NOT NULL,
 evidence_json TEXT NOT NULL, next_action TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS marathon_stability(
 id INTEGER PRIMARY KEY CHECK(id=1), global_done INTEGER NOT NULL CHECK(global_done IN(0,1)),
 automation_limit INTEGER NOT NULL CHECK(automation_limit>=0), expansion_reason TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS marathon_lessons(
 issue_id TEXT PRIMARY KEY, fix TEXT NOT NULL, guard TEXT NOT NULL,
 regression TEXT NOT NULL, evidence_json TEXT NOT NULL);
"""


@dataclass
class StabilityState:
    surfaces: dict[str, CoverageSurface] = field(default_factory=dict)
    fixed_automation_count: int = 5
    store: object = field(default=None, repr=False, compare=False)
    _global_done: bool = field(default=False, init=False, repr=False)
    _lessons: dict = field(default_factory=dict, init=False, repr=False)

    def __post_init__(self):
        if type(self.fixed_automation_count) is not int or not 0 <= self.fixed_automation_count <= 5:
            raise ValueError('Automation count above five requires explicit owner expansion')
        initial = list(self.surfaces.values())
        if any(not isinstance(value, CoverageSurface) or key != value.name for key, value in self.surfaces.items()):
            raise ValueError('Invalid coverage surface collection')
        if self.store is not None:
            with self.store.connect() as conn:
                conn.executescript(SCHEMA)
                conn.execute('INSERT OR IGNORE INTO marathon_stability VALUES(1,0,?,?)', (self.fixed_automation_count, ''))
            self._refresh()
            for surface in initial:
                self.register(surface)

    def _lock(self):
        return self.store.lock if self.store is not None else nullcontext()

    def _refresh(self):
        if self.store is None:
            return
        with self.store.connect() as conn:
            self.surfaces = {row['name']: CoverageSurface(row['name'], row['state'], tuple(json.loads(row['evidence_json'])), row['next_action']) for row in conn.execute('SELECT * FROM marathon_surfaces')}
            meta = conn.execute('SELECT * FROM marathon_stability WHERE id=1').fetchone()
            self.fixed_automation_count = meta['automation_limit']
            self._global_done = bool(meta['global_done'])

    def _evidence_valid(self, refs):
        if not refs:
            return False
        if self.store is None:
            return True  # In-memory contracts do not claim filesystem verification.
        for identity in refs:
            evidence = self.store.one('SELECT path,sha256 FROM evidence WHERE id=?', (identity,))
            try:
                if not evidence or hashlib.sha256(safe_path(self.store.settings.evidence_dir, evidence['path']).read_bytes()).hexdigest() != evidence['sha256']:
                    return False
            except (OSError, ValueError):
                return False
        return True

    def _save_done(self, value):
        self._global_done = bool(value)
        if self.store is not None:
            self.store.execute('UPDATE marathon_stability SET global_done=? WHERE id=1', (int(value),))

    def register(self, surface: CoverageSurface) -> None:
        if not isinstance(surface, CoverageSurface):
            raise ValueError('Expected CoverageSurface')
        with self._lock():
            if self.store is not None and surface.state == SurfaceState.PASS and not self._evidence_valid(surface.evidence):
                raise ValueError('PASS_REQUIRES_INTACT_EVIDENCE')
            if self.store is not None:
                with self.store.connect() as conn:
                    conn.execute('INSERT INTO marathon_surfaces VALUES(?,?,?,?) ON CONFLICT(name) DO UPDATE SET state=excluded.state,evidence_json=excluded.evidence_json,next_action=excluded.next_action',
                                 (surface.name, surface.state.value, canonical_json(surface.evidence), surface.next_action))
                    conn.execute('UPDATE marathon_stability SET global_done=0 WHERE id=1')
                self._refresh()
            else:
                self.surfaces[surface.name] = surface
                self._global_done = False

    def global_done_allowed(self) -> bool:
        with self._lock():
            self._refresh()
            allowed = bool(self.surfaces) and all(s.state == SurfaceState.PASS and (self.store is None or self._evidence_valid(s.evidence)) for s in self.surfaces.values())
            if self.store is not None:
                allowed = allowed and self.store.verify_events()['ok']
            if not allowed:
                self._save_done(False)
            return allowed

    @property
    def global_done(self) -> bool:
        with self._lock():
            return self.global_done_allowed() and self._global_done

    def assert_global_done(self) -> None:
        with self._lock():
            if not self.global_done_allowed():
                names = sorted(k for k, surface in self.surfaces.items() if surface.state != SurfaceState.PASS or (self.store is not None and not self._evidence_valid(surface.evidence)))
                reason = ','.join(names) or ('AUDIT_INVALID' if self.surfaces else 'EMPTY_COVERAGE')
                raise RuntimeError(f'GLOBAL_DONE_BLOCKED:{reason}')
            self._save_done(True)

    def assert_no_automation_sprawl(self, requested_scheduler_count: int) -> None:
        if type(requested_scheduler_count) is not int or requested_scheduler_count < 0:
            raise ValueError('Scheduler count must be a nonnegative integer')
        self._refresh()
        if requested_scheduler_count > self.fixed_automation_count:
            raise RuntimeError('AUTOMATION_SPRAWL_BLOCKED: use work packets inside the approved loops')

    def authorize_automation_expansion(self, limit: int, *, owner_context: dict) -> None:
        """Context must be supplied by an authenticated owner gateway, never request JSON."""
        if type(limit) is not int or limit <= 5:
            raise ValueError('Expansion limit must exceed five')
        if not isinstance(owner_context, dict) or owner_context.get('principal') != 'master' or owner_context.get('authorized') is not True:
            raise ValueError('EXPLICIT_OWNER_EXPANSION_REQUIRED')
        reason = _text(owner_context.get('reason'), 'Owner expansion reason')
        with self._lock():
            if self.store is not None:
                self.store.execute('UPDATE marathon_stability SET automation_limit=?,expansion_reason=? WHERE id=1', (limit, reason))
            self.fixed_automation_count = limit

    def recurring_issue_contract(self, issue_id: str, *, fix: str, regression: str, evidence: Iterable[str], guard: str | None = None) -> dict:
        issue_id = _text(issue_id, 'Issue ID')
        fix, regression = _text(fix, 'Permanent fix'), _text(regression, 'Regression')
        guard = _text(fix if guard is None else guard, 'Guard')
        if isinstance(evidence, str):
            raise ValueError('Evidence must be a collection of references')
        refs = tuple(dict.fromkeys(_text(ref, 'Evidence reference') for ref in evidence))
        if not self._evidence_valid(refs):
            raise ValueError('RECURRING_ISSUE_REQUIRES_INTACT_EVIDENCE')
        lesson = {'issue_id': issue_id, 'fix': fix, 'guard': guard, 'regression': regression, 'evidence': list(refs), 'status': 'GUARDED'}
        if self.store is not None:
            self.store.execute('INSERT INTO marathon_lessons VALUES(?,?,?,?,?) ON CONFLICT(issue_id) DO UPDATE SET fix=excluded.fix,guard=excluded.guard,regression=excluded.regression,evidence_json=excluded.evidence_json',
                               (issue_id, fix, guard, regression, canonical_json(refs)))
        else:
            self._lessons[issue_id] = lesson
        return lesson

    def recurring_issue(self, issue_id: str) -> dict:
        _text(issue_id, 'Issue ID')
        if self.store is not None:
            row = self.store.one('SELECT * FROM marathon_lessons WHERE issue_id=?', (issue_id,))
            if row is None:
                raise ValueError('Unknown recurring issue')
            lesson = {'issue_id': row['issue_id'], 'fix': row['fix'], 'guard': row['guard'], 'regression': row['regression'], 'evidence': json.loads(row['evidence_json']), 'status': 'GUARDED'}
        else:
            if issue_id not in self._lessons:
                raise ValueError('Unknown recurring issue')
            lesson = dict(self._lessons[issue_id])
        if any(not isinstance(lesson[key], str) or not lesson[key].strip() for key in ('issue_id', 'fix', 'guard', 'regression')):
            raise RuntimeError('RECURRING_ISSUE_CONTRACT_INVALID')
        if not self._evidence_valid(lesson['evidence']):
            raise RuntimeError('RECURRING_ISSUE_EVIDENCE_INVALID')
        return lesson
