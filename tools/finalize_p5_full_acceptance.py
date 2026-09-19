#!/usr/bin/env python3
"""Retired legacy P5 finalizer.

Current P5 authority is:
  ci/p5_emulator_from_p4.sh
  -> ci/p5_receipt_contract_check.sh
  -> schema-v1 SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT

This file intentionally cannot manufacture or promote a current P5 PASS.
"""

raise SystemExit(
    "P5_FINALIZE_RETIRED: legacy human/core acceptance path is historical only. "
    "Use ci/p5_emulator_from_p4.sh on the exact promoted P4 APK and validate "
    "P5_RECEIPT.json with ci/p5_receipt_contract_check.sh."
)
