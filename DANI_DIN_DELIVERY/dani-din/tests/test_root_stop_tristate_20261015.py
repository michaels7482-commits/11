"""Isolated ROOT QA regression for V101 STOP tri-state authority.

Source under test: danidin/sovereign_dispatch.py blob
7ba494d88d9ec73c28e9903d4dfb64a9c999687d.
SOURCE-OUT: ROOT-05-STOP-TRISTATE-20261015.
QA ONLY: does not modify, start, or authorize a LIVE engine or worker.
A missing STOP readback must NEVER mean owner's STOP was cleared.
"""
from __future__ import annotations

from dataclasses import replace
import unittest

from danidin.sovereign_dispatch import (
    Assignment, Decision, ExecutorLease, decide, sign_observation,
)

NOW = 1_800_000_000
SECRET = b"Q" * 32
DEVICE_ID = "michael-laptop"
FINGERPRINT = "a" * 64


def fixture():
    assignment = Assignment(
        task_id="test-stop-tristate", owner="master",
        device_id=DEVICE_ID, fingerprint=FINGERPRINT,
        capability="LOCAL_REPORT_EXPORT", idempotency_key="intake:test-stop-tristate",
        not_after=NOW + 120, owner_granted=True, durable_receipt="b" * 64,
    )
    observation = sign_observation(
        SECRET, DEVICE_ID, FINGERPRINT, NOW, "regression-1",
    )
    lease = ExecutorLease(
        holder="isolated-qa", task_id=assignment.task_id,
        fencing_token=3, not_after=NOW + 90, durable=True,
    )
    return dict(
        assignment=assignment, observation=observation, secret=SECRET,
        lease=lease, now=NOW, permitted_capabilities=frozenset({"LOCAL_REPORT_EXPORT"}),
        expected_lease_holder="isolated-qa", last_fencing_token=3,
        desktop_id="desktop-owner-stopped", protected_gui_window=False,
    )


def qa_stop_contract(stop_readback, **kwargs):
    """QA-only proposed fix: ONLY identity-equal False clears owner STOP.

    This shim is NOT installed in V101. ENGINE's single authorized writer
    must implement/validate corresponding source change and fresh STOP reader.
    """
    return decide(owner_stopped=(stop_readback is not False), **kwargs)


class CurrentCandidateKnownRed(unittest.TestCase):
    @unittest.expectedFailure
    def test_unknown_stop_must_not_return_ready(self):
        """RED against pinned candidate: current 'if owner_stopped:' accepts None."""
        self.assertEqual(Decision.STOPPED, decide(owner_stopped=None, **fixture()))


class IsolatedGuardGreen(unittest.TestCase):
    def test_explicit_stop_clear_allows_pure_preflight_only(self):
        self.assertEqual(Decision.READY, qa_stop_contract(False, **fixture()))

    def test_explicit_stop_true_blocks(self):
        self.assertEqual(Decision.STOPPED, qa_stop_contract(True, **fixture()))

    def test_stop_unknown_values_fail_closed(self):
        for unknown in (None, 0, "", [], {}):
            with self.subTest(value=repr(unknown)):
                self.assertEqual(Decision.STOPPED, qa_stop_contract(unknown, **fixture()))

    def test_invalid_lease_stays_blocked(self):
        kwargs = fixture()
        kwargs["lease"] = replace(kwargs["lease"], not_after=NOW)
        self.assertEqual(Decision.BUSY, qa_stop_contract(False, **kwargs))

    def test_wrong_device_stays_blocked(self):
        kwargs = fixture()
        kwargs["assignment"] = replace(kwargs["assignment"], device_id="wrong-device")
        self.assertEqual(Decision.WRONG_DEVICE, qa_stop_contract(False, **kwargs))


if __name__ == "__main__":
    unittest.main()
