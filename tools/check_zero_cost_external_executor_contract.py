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

    marker = "### Firebase Test Lab Spark — CONDITIONAL / SUPPLEMENTARY"
    require(marker in provider, "missing Firebase Spark provider decision")
    require("10 virtual" in provider and "5 physical" in provider,
            "Spark daily no-cost quotas must be recorded")
    require("no billing account" in provider.lower() or "no-card" in provider.lower(),
            "no-billing/no-card boundary must be explicit")
    require("must not substitute canonical P5" in provider,
            "Firebase must not substitute canonical P5")
    require("PARK" in provider, "provider decision must remain PARK until exact-contract capability is proven")

    # The existing Robo adapter is intentionally retired. It must fail closed and
    # explicitly refuse to emit a canonical P5 PASS.
    require("P5_FIREBASE_ROBO_RETIRED" in firebase, "Robo adapter must remain retired")
    require("cannot satisfy the current atomic P5 receipt contract" in firebase,
            "Robo adapter must document why it cannot satisfy P5")
    require("still pass ci/p5_receipt_contract_check.sh" in firebase,
            "future Firebase lane must retain canonical receipt contract")
    require("No P5 PASS is emitted here" in firebase,
            "Robo adapter must explicitly forbid P5 PASS")
    require("exit 2" in firebase, "Robo adapter must fail closed")

    print("ZERO_COST_EXECUTOR_CONTRACT_PASS")


if __name__ == "__main__":
    main()
