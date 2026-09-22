#!/usr/bin/env python3
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
PROVIDER = ROOT / "docs/NO_STANDBY_PROVIDER_DECISIONS.md"
FIREBASE = ROOT / "ci/p5_firebase_robo_from_p4.sh"


def fail(msg: str) -> None:
    print(f"ZERO_COST_EXECUTOR_CONTRACT_FAIL: {msg}", file=sys.stderr)
    raise SystemExit(1)


def require(cond: bool, msg: str) -> None:
    if not cond:
        fail(msg)


def main() -> None:
    provider = PROVIDER.read_text(encoding="utf-8")
    firebase = FIREBASE.read_text(encoding="utf-8")

    # Firebase Test Lab Spark is a supplementary zero-cost capability only.
    # It may never replace canonical P5 unless the exact acceptance/evidence contract is met.
    marker = "### Firebase Test Lab Spark — CONDITIONAL / SUPPLEMENTARY"
    require(marker in provider, "missing Firebase Spark provider decision")
    require("10 virtual" in provider and "5 physical" in provider,
            "Spark daily no-cost quotas must be recorded")
    require("no billing account" in provider.lower() or "no-card" in provider.lower(),
            "no-billing/no-card boundary must be explicit")
    require("must not substitute canonical P5" in provider,
            "Firebase must not substitute canonical P5")
    require("PARK" in provider, "provider decision must remain PARK until exact-contract capability is proven")

    # Existing adapter must remain a non-authoritative capability probe, not a PASS shortcut.
    require("P5" in firebase or "p5" in firebase, "Firebase adapter missing P5 scope")
    require("PASS" not in firebase or "CANONICAL" in firebase or "canonical" in firebase,
            "Firebase adapter must not create an unqualified PASS shortcut")

    print("ZERO_COST_EXECUTOR_CONTRACT_PASS")


if __name__ == "__main__":
    main()
