"""Declared device contracts and routing gates; declarations do not prove live hardware."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from zoneinfo import ZoneInfo


class DeviceRole(str, Enum):
    LAPTOP_PRIMARY = 'LAPTOP_PRIMARY'
    DESKTOP_PROTECTED = 'DESKTOP_PROTECTED'
    ANDROID_S22 = 'ANDROID_S22'


class Applicability(str, Enum):
    EXECUTE = 'EXECUTE'
    VERIFY_ONLY = 'VERIFY_ONLY'
    NOT_APPLICABLE = 'NOT_APPLICABLE'
    WAITING_DEVICE = 'WAITING_DEVICE'


def _text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{label} must be nonempty text')
    return value


@dataclass(frozen=True)
class LiveIdentity:
    """Compatibility name for a caller-declared identity, not observation telemetry."""
    role: DeviceRole
    transport_target: str
    hardware_fingerprint: str
    hostname_alias: str = ''

    def __post_init__(self):
        object.__setattr__(self, 'role', DeviceRole(self.role))
        _text(self.transport_target, 'Transport target')
        _text(self.hardware_fingerprint, 'Hardware fingerprint')
        if not isinstance(self.hostname_alias, str):
            raise ValueError('Hostname alias must be text')


SCHEMA = """
CREATE TABLE IF NOT EXISTS marathon_device_contracts(
 role TEXT PRIMARY KEY, transport_target TEXT NOT NULL,
 hardware_fingerprint TEXT NOT NULL, hostname_alias TEXT NOT NULL,
 provenance TEXT NOT NULL CHECK(provenance='CALLER_DECLARED'));
"""


class FleetGate:
    REQUIRED = frozenset(DeviceRole)

    def __init__(self, *, store=None):
        self.store = store
        self._identities = {}
        if store is not None:
            with store.connect() as conn:
                conn.executescript(SCHEMA)

    @staticmethod
    def validate_matrix(matrix: dict[DeviceRole, tuple[Applicability, str]]) -> None:
        if not isinstance(matrix, dict):
            raise ValueError('Device matrix must be a mapping')
        try:
            roles = {DeviceRole(role) for role in matrix}
        except (TypeError, ValueError) as exc:
            raise ValueError('Unknown device role') from exc
        if roles != FleetGate.REQUIRED:
            missing = FleetGate.REQUIRED - roles
            raise RuntimeError('DEVICE_COVERAGE_MISSING:' + ','.join(sorted(role.value for role in missing)))
        for role, record in matrix.items():
            if not isinstance(record, (tuple, list)) or len(record) != 2:
                raise ValueError('Applicability requires state and reason')
            Applicability(record[0])
            _text(record[1], f'{DeviceRole(role).value} applicability reason')

    @staticmethod
    def _owner_override(context):
        # Callers must derive this context from their authenticated owner gateway.
        return isinstance(context, dict) and context.get('principal') == 'master' and context.get('authorized') is True and context.get('explicit_override') is True and isinstance(context.get('reason'), str) and bool(context['reason'].strip())

    @staticmethod
    def _window_allows(window, at):
        if not isinstance(window, dict) or window.get('timezone') != 'Asia/Jerusalem':
            raise ValueError('Protected window requires Asia/Jerusalem')
        if not isinstance(at, datetime) or at.tzinfo is None or at.utcoffset() is None:
            raise ValueError('Schedule timestamp must be timezone-aware')
        def minutes(value):
            if not isinstance(value, str) or len(value) != 5 or value[2] != ':' or not value[:2].isdigit() or not value[3:].isdigit():
                raise ValueError('Window times require HH:MM')
            hour, minute = int(value[:2]), int(value[3:])
            if hour > 23 or minute > 59:
                raise ValueError('Invalid protected-window time')
            return hour * 60 + minute
        start, end = minutes(window.get('start')), minutes(window.get('end'))
        if start == end:
            raise ValueError('Protected window must have a bounded duration')
        weekdays = window.get('weekdays', tuple(range(7)))
        if not isinstance(weekdays, (tuple, list)) or not weekdays or any(type(day) is not int or not 0 <= day <= 6 for day in weekdays):
            raise ValueError('Window weekdays must be Monday=0 through Sunday=6')
        local = at.astimezone(ZoneInfo('Asia/Jerusalem'))
        minute = local.hour * 60 + local.minute
        if start < end:
            return local.weekday() in weekdays and start <= minute < end
        anchor = local - timedelta(days=1) if minute < end else local
        return anchor.weekday() in weekdays and (minute >= start or minute < end)

    @staticmethod
    def route(expected_role: DeviceRole, identity: LiveIdentity, expected_fingerprint: str, *, applicability=Applicability.EXECUTE, mutation=False, disruptive_ui=False, permitted_window=None, at=None, owner_context=None) -> str:
        expected_role = DeviceRole(expected_role)
        if not isinstance(identity, LiveIdentity):
            raise ValueError('Expected caller-declared LiveIdentity')
        identity.__post_init__()
        _text(expected_fingerprint, 'Expected fingerprint')
        if type(mutation) is not bool or type(disruptive_ui) is not bool:
            raise ValueError('Action classification flags must be booleans')
        applicability = Applicability(applicability)
        if identity.role != expected_role:
            raise RuntimeError('WRONG_DEVICE_ROLE')
        if identity.hardware_fingerprint != expected_fingerprint:
            raise RuntimeError('HARDWARE_IDENTITY_MISMATCH')
        if applicability in {Applicability.WAITING_DEVICE, Applicability.NOT_APPLICABLE} or ((mutation or disruptive_ui) and applicability != Applicability.EXECUTE):
            raise RuntimeError('DEVICE_APPLICABILITY_BLOCKED')
        if expected_role == DeviceRole.DESKTOP_PROTECTED and disruptive_ui and not FleetGate._owner_override(owner_context):
            if permitted_window is None or not FleetGate._window_allows(permitted_window, datetime.now(timezone.utc) if at is None else at):
                raise RuntimeError('PROTECTED_DESKTOP_DISRUPTION_BLOCKED')
        return identity.transport_target

    def authorize_action(self, task_id: str, expected_role: DeviceRole, matrix, identity: LiveIdentity, expected_fingerprint: str, **context) -> str:
        _text(task_id, 'Task ID')
        self.validate_matrix(matrix)
        expected_role = DeviceRole(expected_role)
        return self.route(expected_role, identity, expected_fingerprint, applicability=matrix[expected_role][0], **context)

    def register_identity(self, identity: LiveIdentity) -> None:
        if not isinstance(identity, LiveIdentity):
            raise ValueError('Expected caller-declared LiveIdentity')
        identity.__post_init__()
        if self.store is not None:
            self.store.execute('INSERT INTO marathon_device_contracts VALUES(?,?,?,?,?) ON CONFLICT(role) DO UPDATE SET transport_target=excluded.transport_target,hardware_fingerprint=excluded.hardware_fingerprint,hostname_alias=excluded.hostname_alias',
                               (identity.role.value, identity.transport_target, identity.hardware_fingerprint, identity.hostname_alias, 'CALLER_DECLARED'))
        else:
            self._identities[identity.role] = identity

    def identity_contract(self, role: DeviceRole) -> dict:
        role = DeviceRole(role)
        if self.store is not None:
            row = self.store.one('SELECT * FROM marathon_device_contracts WHERE role=?', (role.value,))
            identity = LiveIdentity(row['role'], row['transport_target'], row['hardware_fingerprint'], row['hostname_alias']) if row else None
        else:
            identity = self._identities.get(role)
        if identity is None:
            raise RuntimeError('WAITING_DEVICE: no caller-declared identity contract')
        return {'identity': identity, 'provenance': 'CALLER_DECLARED', 'hardware_observed': False}
