# SOS — RELEASE TRUTH FAIL-CLOSED CONTRACT — 2026-09-25

Purpose: prevent false PASS.

Rules:
- Never treat the presence of the word PASS anywhere in a receipt as sufficient.
- A receipt must contain an explicit final status or verdict.
- PARTIAL_PASS, PRECONDITION_PASS, PASS_PRECONDITION_ONLY, PREPARED, PENDING, BLOCKED and FAIL are never final PASS.
- Final validation requires the exact frozen source and exact frozen APK identity with no conflicting identity values.
- Final Release Truth requires both a final P6 receipt and a final API36 receipt.
- Missing receipt, missing explicit status, partial/precondition status or identity mismatch fails closed.
- The current validator implementation is not authorized to close Release Truth until its behavior matches this contract and negative regression tests pass.

This contract is evidence policy only; it does not modify the frozen app.
