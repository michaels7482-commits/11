"""Authenticated transport heartbeat for one known device.

Proves possession of a separately provisioned device key, not physical hardware
identity or that task dispatch succeeded. Does not send/network.
The engine must ATOMICALLY claim (device_uid, nonce) in its existing durable
ledger before considering a heartbeat for routing.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import time

SCHEMA = 'v101.device.heartbeat.v1'
FIELDS = frozenset({'schema', 'device_uid', 'role', 'transport', 'hardware_fp',
                    'session_id', 'nonce', 'seq', 'issued_at', 'expires_at',
                    'owner_stop', 'signature'})
ROLES = frozenset({'LAPTOP_PRIMARY', 'DESKTOP_PROTECTED', 'ANDROID_S22'})
_TOKEN = re.compile(r'^[a-zA-Z0-9_-]{8,128}$')
_NONCE = re.compile(r'^[a-f0-9]{32}$')
_SIGNATURE = re.compile(r'^[a-f0-9]{64}$')


class DeviceHeartbeatError(ValueError):
    pass


def _canonical(data: dict) -> bytes:
    return json.dumps(data, ensure_ascii=True, sort_keys=True,
                      separators=(',', ':'), allow_nan=False).encode('ascii')


def _key(key: bytes) -> None:
    if type(key) is not bytes or len(key) < 32:
        raise DeviceHeartbeatError('Device key must be 32+ private bytes')


def _check_fields(data: dict) -> None:
    if type(data) is not dict or set(data) != FIELDS:
        raise DeviceHeartbeatError('Missing or unexpected heartbeat fields')
    for name in ('device_uid', 'transport', 'hardware_fp', 'session_id'):
        if type(data[name]) is not str or not _TOKEN.fullmatch(data[name]):
            raise DeviceHeartbeatError('Invalid device identifier: ' + name)
    if data['schema'] != SCHEMA or data['role'] not in ROLES:
        raise DeviceHeartbeatError('Unsupported heartbeat schema or role')
    if (type(data['nonce']) is not str or not _NONCE.fullmatch(data['nonce'])
            or type(data['signature']) is not str or not _SIGNATURE.fullmatch(data['signature'])):
        raise DeviceHeartbeatError('Invalid nonce or signature')
    if (type(data['seq']) is not int or data['seq'] < 1
            or type(data['issued_at']) is not int
            or type(data['expires_at']) is not int
            or type(data['owner_stop']) is not bool):
        raise DeviceHeartbeatError('Invalid sequence, clock or stop flag')


def issue_heartbeat(*, device_key: bytes, device_uid: str, role: str,
                    transport: str, hardware_fp: str, session_id: str,
                    seq: int, issued_at: int | None = None,
                    ttl_seconds: int = 45, owner_stop: bool = False) -> dict:
    """Only call locally: device key must never be stored in Git/Drive/prompts."""
    _key(device_key)
    if type(ttl_seconds) is not int or not 1 <= ttl_seconds <= 90:
        raise DeviceHeartbeatError('TTL must be 1..90 seconds')
    now = int(time.time()) if issued_at is None else issued_at
    body = dict(schema=SCHEMA, device_uid=device_uid, role=role,
                transport=transport, hardware_fp=hardware_fp,
                session_id=session_id, nonce=secrets.token_hex(16),
                seq=seq, issued_at=now, expires_at=now + ttl_seconds,
                owner_stop=owner_stop, signature='0' * 64)
    _check_fields(body)
    unsigned = {k: v for k, v in body.items() if k != 'signature'}
    body['signature'] = hmac.new(device_key, _canonical(unsigned), hashlib.sha256).hexdigest()
    return body


def verify_heartbeat(receipt: dict, *, device_key: bytes,
                     expected_uid: str, expected_role: str,
                     expected_transport: str, expected_hardware_fp: str,
                     seen_nonces: set[str], now: int | None = None) -> dict:
    """Check transport envelope; durable atomic nonce claim is caller's duty."""
    _key(device_key)
    _check_fields(receipt)
    expected = dict(device_uid=expected_uid, role=expected_role,
                    transport=expected_transport, hardware_fp=expected_hardware_fp)
    if any(receipt[k] != v for k, v in expected.items()):
        raise DeviceHeartbeatError('Target or hardware contract mismatch')
    if receipt['nonce'] in seen_nonces:
        raise DeviceHeartbeatError('Repeated heartbeat nonce')
    current = int(time.time()) if now is None else now
    if (type(current) is not int or receipt['issued_at'] > current + 5
            or current - receipt['issued_at'] > 90
            or receipt['expires_at'] <= current
            or not 1 <= receipt['expires_at'] - receipt['issued_at'] <= 90):
        raise DeviceHeartbeatError('Heartbeat is stale or clock is invalid')
    if receipt['owner_stop']:
        raise DeviceHeartbeatError('Owner stop flag present')
    unsigned = {k: v for k, v in receipt.items() if k != 'signature'}
    expected_sig = hmac.new(device_key, _canonical(unsigned), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(receipt['signature'], expected_sig):
        raise DeviceHeartbeatError('Heartbeat signature mismatch')
    return {'verified': True, 'provenance': 'DEVICE_KEY_POSSESSION_ONLY',
            'device_uid': receipt['device_uid'], 'role': receipt['role'],
            'transport': receipt['transport'], 'nonce': receipt['nonce'],
            'session_id': receipt['session_id'], 'seq': receipt['seq'],
            'expires_at': receipt['expires_at'],
            'requires_atomic_nonce_claim': True,
            'physical_hardware_observed': False, 'task_execution_proven': False}
