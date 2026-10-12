"""Reproducible contract tests. 2048 generated combinations are TEST CASES, not agents."""
import itertools
from dataclasses import replace
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from danidin.sovereign_dispatch import (Assignment, Observation, ExecutorLease, Decision,
    check_observation, sign_observation, decide, single_device_no_failover)

SECRET = bytes.fromhex('17' * 32)
FINGERPRINT = 'c' * 64
LAPTOP = 'shmidt-laptop'
DESKTOP = 'shmidt-desktop'
NOW = 1770000000


def good():
    assignment = Assignment('task-77', 'master', LAPTOP, FINGERPRINT, 'source.read', 'dedup-task77', NOW + 120,
                            True, 'c' * 64)
    observation = sign_observation(SECRET, LAPTOP, FINGERPRINT, NOW - 5, 'epoch-42')
    lease = ExecutorLease('agent-laptop', assignment.task_id, 8, NOW + 120, True)
    return assignment, observation, lease


def gate(a, o, l, **options):
    config = dict(now=NOW, owner_stopped=False, permitted_capabilities=frozenset({'source.read'}),
                  expected_lease_holder='agent-laptop', last_fencing_token=8, desktop_id=DESKTOP,
                  durable_receipt_verified=True)
    config.update(options)
    return decide(a, o, SECRET, l, **config)


class IndependentGateTests(unittest.TestCase):
    def test_approved_exact_task_is_ready(self):
        self.assertEqual(gate(*good()), Decision.READY)

    def test_owner_stop_beats_everything(self):
        self.assertEqual(gate(*good(), owner_stopped=True), Decision.STOPPED)

    def test_no_receipt_means_no_execution(self):
        a, o, l = good()
        self.assertEqual(gate(replace(a, durable_receipt=''), o, l), Decision.NOT_DURABLE)

    def test_claimed_device_without_hmac_cannot_execute(self):
        a, o, l = good()
        self.assertEqual(gate(a, replace(o, signature='0' * 64), l), Decision.WAITING_DEVICE)

    def test_wrong_device_is_never_failover(self):
        a, o, l = good()
        self.assertEqual(gate(a, replace(o, device_id=DESKTOP), l), Decision.WRONG_DEVICE)
        self.assertFalse(single_device_no_failover(a, DESKTOP))

    def test_stale_proof_and_clock_skew(self):
        a, o, l = good()
        self.assertEqual(gate(a, sign_observation(SECRET, LAPTOP, FINGERPRINT, NOW - 91, 'old'), l), Decision.WAITING_DEVICE)
        self.assertEqual(gate(a, sign_observation(SECRET, LAPTOP, FINGERPRINT, NOW + 11, 'future'), l), Decision.WAITING_DEVICE)

    def test_uncertain_external_action_never_retried(self):
        a, o, l = good()
        for state in ('RUNNING_UNCERTAIN', 'UNKNOWN', 'DISPATCHED_UNACKNOWLEDGED', 'ACTION_UNCERTAIN'):
            with self.subTest(state=state):
                self.assertEqual(gate(replace(a, existing_state=state), o, l), Decision.RECONCILE_REQUIRED)

    def test_completed_not_executed_again(self):
        a, o, l = good()
        self.assertEqual(gate(replace(a, existing_state='DONE_VERIFIED'), o, l), Decision.ALREADY_DONE)

    def test_fencing_holder_expiration(self):
        a, o, l = good()
        self.assertEqual(gate(a, o, replace(l, holder='rival')), Decision.BUSY)
        self.assertEqual(gate(a, o, replace(l, fencing_token=7)), Decision.BUSY)
        self.assertEqual(gate(a, o, replace(l, not_after=NOW)), Decision.BUSY)
        self.assertEqual(gate(a, o, replace(l, durable=False)), Decision.BUSY)

    def test_private_export_browser_payment_and_desktop_fail_closed(self):
        a, o, l = good()
        for flags in ({'paid': True}, {'cost_limit_nis': 1}, {'private_export': True},
                      {'irreversible': True}, {'personal_browser': True}):
            with self.subTest(flags=flags):
                self.assertEqual(gate(replace(a, **flags), o, l), Decision.ACTION_BLOCKED)
        d = replace(a, device_id=DESKTOP)
        do = sign_observation(SECRET, DESKTOP, FINGERPRINT, NOW - 5, 'desktop')
        self.assertEqual(gate(d, do, l), Decision.ACTION_BLOCKED)
        self.assertEqual(gate(replace(d, allow_desktop=True, gui=True), do, l), Decision.ACTION_BLOCKED)
        self.assertEqual(gate(replace(d, allow_desktop=True, gui=True), do, l, protected_gui_window=True), Decision.READY)

    def test_receipt_format_is_not_durable_commit_proof(self):
        a, o, l = good()
        self.assertEqual(gate(a, o, l, durable_receipt_verified=False), Decision.NOT_DURABLE)
        self.assertEqual(gate(a, o, l, durable_receipt_verified='true'), Decision.NOT_DURABLE)
        self.assertEqual(gate(a, o, l, durable_receipt_verified=True), Decision.READY)

    def test_2048_generated_safety_combinations(self):
        """All 2^11 combinations checked for explicit allow-if-and-only-if gates."""
        a, o, l = good()
        count = 0
        for bits in itertools.product((False, True), repeat=11):
            stop, owner, durable, fresh, correct_host, capability, clean, expiry, lease_held, fence, same_task = bits
            a2 = replace(a,
                owner_granted=owner,
                durable_receipt=a.durable_receipt if durable else '',
                paid=not clean,
                not_after=NOW + 120 if expiry else NOW,
                task_id='task-77' if same_task else 'other-task')
            o2 = o if fresh and correct_host else (
                sign_observation(SECRET, DESKTOP if not correct_host else LAPTOP,
                                 FINGERPRINT, NOW - (5 if fresh else 100), 'nonce-x'))
            l2 = replace(l, holder='agent-laptop' if lease_held else 'other-agent', fencing_token=8 if fence else 7)
            caps = frozenset({'source.read'}) if capability else frozenset()
            result = gate(a2, o2, l2, owner_stopped=stop, permitted_capabilities=caps)
            expected_ready = (not stop and owner and durable and fresh and correct_host and capability and clean
                              and expiry and lease_held and fence and same_task)
            self.assertEqual(result == Decision.READY, expected_ready, bits)
            count += 1
        self.assertEqual(count, 2048)


if __name__ == '__main__':
    unittest.main()
