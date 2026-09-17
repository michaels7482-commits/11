#!/usr/bin/env python3
"""Machine-readable SOS RC build authorization gate.

This checker authorizes executors to build only the accepted immutable P4-open RC.
It deliberately does NOT claim P4 promotion: promotionAllowed stays false until
canonical APK/AAB, reproducibility, and independent retrieval verification pass.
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
    if state.get("schemaVersion") != 3:
        raise SystemExit("SOS_RC_STATE_FAIL: unsupported schemaVersion")
    return state


def frozen_build_binding(state: dict) -> tuple[str, str]:
    if state.get("status") != "FROZEN_ACCEPTED_P4_OPEN" or state.get("promotionAllowed") is not False:
        raise SystemExit(
            "SOS_RC_STATE_BLOCKED: "
            f"status={state.get('status', 'UNKNOWN')} promotionAllowed={state.get('promotionAllowed')}"
        )
    if state.get("nextGate") != "P4_CANONICAL_BUILD_AND_INDEPENDENT_ARTIFACT_VERIFICATION":
        raise SystemExit("SOS_RC_STATE_FAIL: nextGate is not canonical P4 build/verification")

    rc = state.get("currentRc") or {}
    ref = rc.get("ref", "")
    sha = rc.get("sha", "")
    tree = rc.get("tree", "")
    match = REF_RE.fullmatch(ref)
    if not match or not FULL_SHA_RE.fullmatch(sha) or match.group(1) != sha:
        raise SystemExit("SOS_RC_STATE_FAIL: currentRc ref/SHA binding is invalid")
    if not FULL_SHA_RE.fullmatch(tree):
        raise SystemExit("SOS_RC_STATE_FAIL: currentRc tree is invalid")
    if rc.get("immutable") is not True or rc.get("fullShaBound") is not True:
        raise SystemExit("SOS_RC_STATE_FAIL: currentRc immutability/full-SHA binding is not locked")
    if rc.get("t1Result") != "PASS" or rc.get("independentSafetyRedTeam") != "PASS":
        raise SystemExit("SOS_RC_STATE_FAIL: currentRc lacks T1/Red-Team PASS")

    eligibility = state.get("freezeEligibility") or {}
    required = (
        "freshCandidateIdentity",
        "staticPreflightExecution",
        "android16Readiness",
        "independentSafetyRedTeam",
        "refShaTreeVerification",
    )
    for key in required:
        if eligibility.get(key) != "PASS":
            raise SystemExit(f"SOS_RC_STATE_FAIL: freezeEligibility {key} is not PASS")
    if eligibility.get("releaseGate77") != "77/77_PASS":
        raise SystemExit("SOS_RC_STATE_FAIL: releaseGate77 is not 77/77_PASS")
    return ref, sha


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", default="docs/SOS_RC_STATE.json")
    parser.add_argument(
        "--require-frozen",
        action="store_true",
        help="Fail unless an immutable T1+Red-Team-passed P4-open RC is authorized for build",
    )
    parser.add_argument("--expected-ref")
    parser.add_argument("--expected-sha")
    args = parser.parse_args()

    state = load_state(Path(args.state))
    if not args.require_frozen:
        print(f"SOS_RC_STATE={state.get('status', 'UNKNOWN')}")
        print(f"BUILD_AUTHORIZED={str(state.get('status') == 'FROZEN_ACCEPTED_P4_OPEN').lower()}")
        print(f"PROMOTION_ALLOWED={str(state.get('promotionAllowed') is True).lower()}")
        return

    ref, sha = frozen_build_binding(state)
    if args.expected_ref and args.expected_ref != ref:
        raise SystemExit(f"SOS_RC_STATE_FAIL: expected ref {args.expected_ref} != current {ref}")
    if args.expected_sha and args.expected_sha != sha:
        raise SystemExit(f"SOS_RC_STATE_FAIL: expected sha {args.expected_sha} != current {sha}")

    print("SOS_RC_STATE_PASS")
    print("BUILD_AUTHORIZED=true")
    print("PROMOTION_ALLOWED=false")
    print(f"RC_REF={ref}")
    print(f"RC_SHA={sha}")


if __name__ == "__main__":
    main()
