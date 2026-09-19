#!/usr/bin/env python3
"""Retired legacy P5 receipt normalizer.

Current P5 PASS must be emitted directly by ci/p5_emulator_from_p4.sh after
runtime execution and then validated by ci/p5_receipt_contract_check.sh.
A legacy text receipt may not be upgraded into current schema-v1 authority.
"""
raise SystemExit(
    "P5_RECEIPT_NORMALIZER_RETIRED: legacy receipts cannot be promoted to current P5 PASS. "
    "Run ci/p5_emulator_from_p4.sh on the exact promoted P4 APK."
)
