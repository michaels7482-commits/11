#!/usr/bin/env python3
"""Offline regression tests; these do not execute or certify Android P5."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

HARNESS = Path(__file__).with_name('p5_emulator_from_p4.sh').resolve()

class InputGuards(unittest.TestCase):
    def run_case(self, state_hash=None, receipt_hash=None, source='a' * 40):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'docs').mkdir()
            (root / 'bin').mkdir()
            evidence = root / 'evidence'
            evidence.mkdir()
            payload = b'offline APK fixture, not an Android binary'
            digest = hashlib.sha256(payload).hexdigest()
            (evidence / 'test.apk').write_bytes(payload)
            state = {'currentRc': {'sha': 'a' * 40, 'apkSha256': digest if state_hash is None else state_hash}}
            receipt = {'result': 'PASS', 'kind': 'SOS_P4_INDEPENDENT_EVIDENCE_RECEIPT',
                       'promotionEligible': True, 'independentRetrievalVerified': True,
                       'sourceSha': source, 'apk': {'file': 'test.apk', 'sha256': digest if receipt_hash is None else receipt_hash}}
            (root / 'docs/SOS_RC_STATE.json').write_text(json.dumps(state))
            (evidence / 'P4_INDEPENDENT_RECEIPT.json').write_text(json.dumps(receipt))
            adb = root / 'bin/adb'
            adb.write_text('#!/bin/sh\necho ADB_BOUNDARY_REACHED >&2\nexit 77\n')
            adb.chmod(0o755)
            env = dict(os.environ, PATH=str(root / 'bin') + os.pathsep + os.environ['PATH'])
            return subprocess.run(['bash', str(HARNESS), str(evidence), str(root / 'out')],
                                  cwd=root, env=env, capture_output=True, text=True)

    def test_matching_identity_reaches_device_boundary(self):
        result = self.run_case()
        self.assertEqual(result.returncode, 77, result.stderr)
        self.assertIn('ADB_BOUNDARY_REACHED', result.stderr)

    def test_wrong_canonical_hash_stops_before_device(self):
        result = self.run_case(state_hash='b' * 64)
        self.assertEqual(result.returncode, 2)
        self.assertIn('does not match current RC', result.stderr)
        self.assertNotIn('ADB_BOUNDARY_REACHED', result.stderr)

    def test_invalid_canonical_hash_stops_before_device(self):
        for value in ('', 'not-a-hash', 123):
            with self.subTest(value=value):
                result = self.run_case(state_hash=value)
                self.assertEqual(result.returncode, 2)
                self.assertNotIn('ADB_BOUNDARY_REACHED', result.stderr)

    def test_mismatched_source_stops_before_device(self):
        result = self.run_case(source='c' * 40)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn('ADB_BOUNDARY_REACHED', result.stderr)

    def test_tampered_apk_stops_before_device(self):
        result = self.run_case(state_hash='d' * 64, receipt_hash='d' * 64)
        self.assertEqual(result.returncode, 2)
        self.assertIn('APK hash mismatch', result.stderr)
        self.assertNotIn('ADB_BOUNDARY_REACHED', result.stderr)

    def test_permission_audit(self):
        script = HARNESS.read_text()
        start = script.index("! grep -q 'android.permission.READ_CONTACTS'")
        end = script.index("if grep -E 'FATAL EXCEPTION", start)
        audit = script[start:end]
        forbidden = ('READ_CONTACTS', 'READ_SMS', 'RECEIVE_SMS', 'CALL_PHONE',
                     'ACCESS_FINE_LOCATION', 'INTERNET', 'ACCESS_COARSE_LOCATION',
                     'ACCESS_BACKGROUND_LOCATION', 'RECORD_AUDIO', 'POST_NOTIFICATIONS')
        with tempfile.TemporaryDirectory() as folder:
            package = Path(folder) / 'package.txt'
            for permission in (None,) + forbidden:
                with self.subTest(permission=permission):
                    package.write_text('android.permission.SEND_SMS\n' +
                                       (f'android.permission.{permission}\n' if permission else ''))
                    result = subprocess.run(['bash', '-c', 'set -euo pipefail\nfail() { exit 2; }\n' + audit],
                                            env=dict(os.environ, OUT=folder), capture_output=True)
                    self.assertEqual(result.returncode, 0 if permission is None else 2)

if __name__ == '__main__':
    unittest.main(verbosity=2)
