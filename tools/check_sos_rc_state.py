#!/usr/bin/env python3
"""Machine-readable SOS RC promotion gate.

This checker is intentionally independent from the Android build itself. Executors call it
before selecting a frozen RC; candidate freeze-validation can still run static tests while
status is REFREEZE_REQUIRED.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

FULL_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
REF_RE = re.compile(r"^build/sos-rc-[0-9-]+-([0-9a-f]{40})$")


def load_state(path: Path) -> dict:
    if not path.is_file():
        raise SystemExit(f"SOS_RC_STATE_FAIL: missing {path}")
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise SystemExit(f"SOS_RC_STATE_FAIL: invalid JSON: {exc}") from exc
    if state.get("schemaVersion") != 1:
        raise SystemExit("SOS_RC_STATE_FAIL: unsupported schemaVersion")
    return state


def accepted_binding(state: dict) -> tuple[str, str]:
    if state.get("status") != "FROZEN_ACCEPTED" or state.get("promotionAllowed") is not True:
        raise SystemExit(
            "SOS_RC_STATE_BLOCKED: "
            f"status={state.get('status', 'UNKNOWN')} promotionAllowed={state.get('promotionAllowed')}"
        )
    rc = state.get("acceptedRc") or {}
    ref = rc.get("ref", "")
    sha = rc.get("sha", "")
    match = REF_RE.fullmatch(ref)
    if not match or not FULL_SHA_RE.fullmatch(sha) or match.group(1) != sha:
        raise SystemExit("SOS_RC_STATE_FAIL: acceptedRc ref/SHA binding is invalid")
    return ref, sha


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--state",
        default="docs/SOS_RC_STATE.json",
        help="Path to SOS RC state JSON",
    )
    parser.add_argument(
        "--require-frozen",
        action="store_true",
        help="Fail unless state is FROZEN_ACCEPTED and ref is bound to full SHA",
    )
    parser.add_argument(
        "--expected-ref",
        help="Optional expected RC ref; requires --require-frozen",
    )
    parser.add_argument(
        "--expected-sha",
        help="Optional expected RC SHA; requires --require-frozen",
    )
    args = parser.parse_args()

    state = load_state(Path(args.state))
    if not args.require_frozen:
        print(f"SOS_RC_STATE={state.get('status', 'UNKNOWN')}")
        print(f"PROMOTION_ALLOWED={str(state.get('promotionAllowed') is True).lower()}")
        return

    ref, sha = accepted_binding(state)
    if args.expected_ref and args.expected_ref != ref:
        raise SystemExit(f"SOS_RC_STATE_FAIL: expected ref {args.expected_ref} != accepted {ref}")
    if args.expected_sha and args.expected_sha != sha:
        raise SystemExit(f"SOS_RC_STATE_FAIL: expected sha {args.expected_sha} != accepted {sha}")

    print("SOS_RC_STATE_PASS")
    print(f"RC_REF={ref}")
    print(f"RC_SHA={sha}")


if __name__ == "__main__":
    main()
