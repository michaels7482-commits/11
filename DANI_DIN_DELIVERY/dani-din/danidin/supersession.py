"""Durable, monotonic authority registry; unknown or ambiguous authority blocks execution."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math


class AuthorityState(str, Enum):
    ACTIVE = 'ACTIVE'
    SUPERSEDED = 'SUPERSEDED'
    HISTORY = 'HISTORY'
    TOMBSTONED = 'TOMBSTONED'
    REVIEW = 'REVIEW'


@dataclass(frozen=True)
class AuthorityItem:
    key: str
    state: AuthorityState
    revision: int
    explicit_user_order: int = 0
    verified_at: float = 0.0
    replacement: str = ''

    def __post_init__(self):
        if not isinstance(self.key, str) or not self.key.strip():
            raise ValueError('Authority key must be nonempty')
        object.__setattr__(self, 'state', AuthorityState(self.state))
        for name in ('revision', 'explicit_user_order'):
            value = getattr(self, name)
            if type(value) is not int or value < 0:
                raise ValueError(f'{name} must be a nonnegative integer')
        if isinstance(self.verified_at, bool) or not isinstance(self.verified_at, (int, float)) or not math.isfinite(self.verified_at) or self.verified_at < 0:
            raise ValueError('verified_at must be a finite nonnegative timestamp')
        if not isinstance(self.replacement, str) or self.replacement == self.key:
            raise ValueError('Invalid replacement authority')


SCHEMA = """
CREATE TABLE IF NOT EXISTS marathon_authority(
 key TEXT PRIMARY KEY, state TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision>=0),
 explicit_user_order INTEGER NOT NULL CHECK(explicit_user_order>=0),
 verified_at REAL NOT NULL CHECK(verified_at>=0), replacement TEXT NOT NULL);
"""


class SupersessionRegistry:
    def __init__(self, items=(), *, store=None):
        self.store = store
        self.items = {}
        items = tuple(items)
        for item in items:
            self._validate(item)
        if store is not None:
            with store.connect() as conn:
                conn.executescript(SCHEMA)
                conn.execute('BEGIN IMMEDIATE')
                current = self._read(conn)
                for item in items:
                    self._check_write(current.get(item.key), item)
                    current[item.key] = item
                for item in items:
                    self._write(conn, item)
                self.items = current
        else:
            for item in items:
                self.put(item)

    @staticmethod
    def _validate(item):
        if not isinstance(item, AuthorityItem):
            raise ValueError('Expected AuthorityItem')
        item.__post_init__()

    @staticmethod
    def _read(conn):
        return {row['key']: AuthorityItem(**dict(row)) for row in conn.execute('SELECT * FROM marathon_authority')}

    def _refresh(self):
        if self.store is not None:
            with self.store.connect() as conn:
                self.items = self._read(conn)

    @staticmethod
    def _check_write(old, item):
        if old is None or old == item:
            return
        if item.revision < old.revision or item.explicit_user_order < old.explicit_user_order or item.verified_at < old.verified_at:
            raise ValueError('STALE_AUTHORITY_WRITE')
        if item.revision == old.revision:
            raise ValueError('EQUAL_REVISION_AUTHORITY_CONFLICT')
        if old.state == AuthorityState.TOMBSTONED and item.state != AuthorityState.TOMBSTONED:
            raise ValueError('TOMBSTONE_REACTIVATION_BLOCKED: use a new authority key')

    @staticmethod
    def _write(conn, item):
        conn.execute('INSERT INTO marathon_authority VALUES(?,?,?,?,?,?) ON CONFLICT(key) DO UPDATE SET state=excluded.state,revision=excluded.revision,explicit_user_order=excluded.explicit_user_order,verified_at=excluded.verified_at,replacement=excluded.replacement',
                     (item.key, item.state.value, item.revision, item.explicit_user_order, item.verified_at, item.replacement))

    def put(self, item: AuthorityItem):
        self._validate(item)
        if self.store is not None:
            with self.store.connect() as conn:
                conn.execute('BEGIN IMMEDIATE')
                current = self._read(conn)
                self._check_write(current.get(item.key), item)
                self._write(conn, item)
                current[item.key] = item
                self.items = current
        else:
            self._check_write(self.items.get(item.key), item)
            self.items[item.key] = item

    def require_active(self, key: str) -> AuthorityItem:
        self._refresh()
        item = self.items.get(key)
        if item is None:
            raise RuntimeError('UNKNOWN_AUTHORITY_FAIL_CLOSED')
        if item.state != AuthorityState.ACTIVE:
            raise RuntimeError(f'NON_ACTIVE_AUTHORITY:{item.state.value}:{item.replacement}')
        return item

    def resolve(self, *candidates: AuthorityItem) -> AuthorityItem:
        if not candidates:
            raise ValueError('No authority candidates')
        self._refresh()
        known = {}
        for candidate in candidates:
            self._validate(candidate)
            item = self.items.get(candidate.key)
            if item is None:
                raise RuntimeError('UNKNOWN_AUTHORITY_FAIL_CLOSED')
            if candidate != item:
                raise RuntimeError('STALE_AUTHORITY_CANDIDATE')
            known[item.key] = item
        rank = lambda item: (item.explicit_user_order, item.verified_at, item.revision)
        highest = max(rank(item) for item in known.values())
        winners = [item for item in known.values() if rank(item) == highest]
        if len(winners) != 1:
            raise RuntimeError('AMBIGUOUS_AUTHORITY_FAIL_CLOSED')
        chosen = winners[0]
        if chosen.state != AuthorityState.ACTIVE:
            raise RuntimeError(f'RESOLVED_NON_ACTIVE:{chosen.key}:{chosen.state.value}')
        return chosen
