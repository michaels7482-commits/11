#!/usr/bin/env python3
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]

CANONICAL = ROOT / "ci/p5_emulator_from_p4.sh"
CONTRACT = ROOT / "ci/p5_receipt_contract_check.sh"
FORBIDDEN_SECOND_AUTHORITY = ROOT / "ci/p5_finalize_after_visual_review.py"
DELEGATES = {
    ROOT / "ci/p5_gate_from_p4.sh": "P5_GATE_CANONICAL_DELEGATION",
    ROOT / "ci/p5_emulator_acceptance_v2.sh": "P5_V2_RETIRED",
    ROOT / "ci/p5_agentic_dispatch.sh": "P5_AGENTIC_DISPATCH_CANONICAL_ONLY",
}
RETIRED = {
    ROOT / "ci/p5_emulator_acceptance.sh": "P5_LEGACY_ACCEPTANCE_RETIRED",
    ROOT / "ci/p5_no_sim_acceptance.sh": "P5_NO_SIM_LEGACY_RETIRED",
    ROOT / "ci/p5_route_acceptance.sh": "P5_ROUTE_LEGACY_RETIRED",
    ROOT / "ci/p5_firebase_robo_from_p4.sh": "P5_FIREBASE_ROBO_RETIRED",
    ROOT / "tools/normalize_p5_receipt.py": "P5_RECEIPT_NORMALIZER_RETIRED",
    ROOT / "tools/finalize_p5_receipt.py": "P5_AUTOMATED_CORE_FINALIZER_RETIRED",
    ROOT / "tools/finalize_p5_full_acceptance.py": "P5_FINALIZE_RETIRED",
}

def fail(msg: str) -> None:
    print("P5 SINGLE AUTHORITY GATE FAIL: " + msg, file=sys.stderr)
    raise SystemExit(1)

def main() -> None:
    c = CANONICAL.read_text(encoding="utf-8")
    contract = CONTRACT.read_text(encoding="utf-8")
    if FORBIDDEN_SECOND_AUTHORITY.exists():
        fail("separate P5 finalizer would create a second PASS authority")
    required = (
        '"kind": "SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT"',
        '"p5Pass": True',
        '"installedApkSha256": installed_apk_sha256',
        '"permissionDeniedFallbackExactTargetMessage": "PASS"',
        '"realSmsSent": False',
        'bash "$ROOT/ci/p5_receipt_contract_check.sh"',
    )
    for needle in required:
        if needle not in c:
            fail(f"canonical harness missing {needle}")

    for needle in (
        "P5_VISUAL_REVIEW.json",
        "noTextClipping",
        "noTextOverlap",
        "noHiddenPrimaryActions",
        "trafficLightButtonsVisible",
        "rtlHebrewReadable",
        "darkModeUsable",
        "fallbackComposerReadable",
        "visual evidence hash mismatch",
    ):
        if needle not in contract:
            fail(f"canonical receipt contract missing visual fail-closed token: {needle}")

    for path, marker in DELEGATES.items():
        t = path.read_text(encoding="utf-8")
        if marker not in t:
            fail(f"{path.relative_to(ROOT)} missing delegation marker")
        if "ci/p5_emulator_from_p4.sh" not in t:
            fail(f"{path.relative_to(ROOT)} does not delegate to canonical harness")
        for forbidden in ("pm grant", "SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT", "P5_RECEIPT.json"):
            if forbidden in t:
                fail(f"{path.relative_to(ROOT)} contains alternate P5 authority token: {forbidden}")

    for path, marker in RETIRED.items():
        t = path.read_text(encoding="utf-8")
        if marker not in t:
            fail(f"{path.relative_to(ROOT)} missing retirement marker")
        for forbidden in (
            "pm grant",
            '"p5Pass":True',
            '"p5Pass": True',
            '"kind":"SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT"',
            '"kind": "SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT"',
            "P5_FIREBASE_PASS",
            "P5_V2_PASS",
            "P5_ROUTE_PASS",
            "P5_NO_SIM_PASS",
        ):
            if forbidden in t:
                fail(f"{path.relative_to(ROOT)} can still resemble PASS authority: {forbidden}")

    print("P5 SINGLE AUTHORITY GATE PASS: only ci/p5_emulator_from_p4.sh can emit current P5 PASS")

if __name__ == "__main__":
    main()
