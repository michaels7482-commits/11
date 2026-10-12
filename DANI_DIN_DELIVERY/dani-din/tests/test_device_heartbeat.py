"""Contract tests: nonce/replay, stale, target and 1000 mutations."""
from __future__ import annotations

import unittest
from danidin.device_heartbeat import (
    issue_heartbeat, verify_heartbeat, DeviceHeartbeatError)

KEY = b'Q' * 32  # TEST ONLY — not a device credential
NOW = 1791829200
UID = 'verifiedlaptopunit01'
FP = 'boundhardware001'
TARGET = 'dani-laptop01'
SESSION = 'bootvalid001'
ROLE = 'LAPTOP_PRIMARY'


def issued(now=NOW):
    return issue_heartbeat(device_key=KEY, device_uid=UID, role=ROLE,
                           transport=TARGET, hardware_fp=FP,
                           session_id=SESSION, seq=1, issued_at=now)


def verified(r, *, seen=None, now=NOW):
    return verify_heartbeat(r, device_key=KEY, expected_uid=UID,
                            expected_role=ROLE, expected_transport=TARGET,
                            expected_hardware_fp=FP, seen_nonces=set() if seen is None else seen,
                            now=now)


class DeviceHeartbeatTests(unittest.TestCase):
    def test_correct_fresh_signed_receipt(self):
        r = issued()
        result = verified(r)
        self.assertTrue(result['verified'])
        self.assertFalse(result['physical_hardware_observed'])
        self.assertTrue(result['requires_atomic_nonce_claim'])
        self.assertFalse(result['task_execution_proven'])

    def test_owner_stop_is_hard_block(self):
        r = issue_heartbeat(device_key=KEY, device_uid=UID, role=ROLE,
                            transport=TARGET, hardware_fp=FP, session_id=SESSION,
                            seq=1, issued_at=NOW, owner_stop=True)
        with self.assertRaises(DeviceHeartbeatError):
            verified(r)

    def test_exact_target_no_fallback(self):
        r = issued()
        with self.assertRaisesRegex(DeviceHeartbeatError, 'Target'):
            verify_heartbeat(r, device_key=KEY, expected_uid=UID,
                             expected_role=ROLE, expected_transport='another-device',
                             expected_hardware_fp=FP, seen_nonces=set(), now=NOW)

    def test_expiry_and_replay_fail_closed(self):
        r = issued()
        with self.assertRaisesRegex(DeviceHeartbeatError, 'nonce'):
            verified(r, seen={r['nonce']})
        with self.assertRaisesRegex(DeviceHeartbeatError, 'stale'):
            verified(r, now=NOW + 100)

    def test_1000_tampered_heartbeats_all_rejected(self):
        original = issued()
        fields = ('role', 'device_uid', 'transport', 'hardware_fp',
                  'session_id', 'nonce', 'seq', 'issued_at', 'expires_at',
                  'owner_stop', 'signature', 'schema')
        for i in range(1000):
            r = dict(original)
            k = fields[i % len(fields)]
            if k == 'owner_stop':
                r[k] = True
            elif k in ('issued_at', 'expires_at', 'seq'):
                r[k] += i + 1
            elif k == 'signature':
                r[k] = ('0' if r[k][0] != '0' else '1') + r[k][1:]
            elif k == 'nonce':
                r[k] = ('0' if r[k][0] != '0' else '1') + r[k][1:]
            else:
                r[k] = r[k] + str(i)
            with self.subTest(case=i, field=k), self.assertRaises(DeviceHeartbeatError):
                verified(r)

    def test_short_secret_rejected(self):
        with self.assertRaises(DeviceHeartbeatError):
            issue_heartbeat(device_key=b'abc', device_uid=UID, role=ROLE,
                            transport=TARGET, hardware_fp=FP,
                            session_id=SESSION, seq=1, issued_at=NOW)


if __name__ == '__main__':
    unittest.main()
