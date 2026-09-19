#!/usr/bin/env python3
"""Retired automated-core receipt finalizer.

The historical automated-core receipt never had authority to claim full P5.
Current P5 authority is the atomic schema-v1 receipt produced by
ci/p5_emulator_from_p4.sh and validated by ci/p5_receipt_contract_check.sh.
"""
raise SystemExit(
    "P5_AUTOMATED_CORE_FINALIZER_RETIRED: partial/legacy receipts cannot become P5 PASS."
)
