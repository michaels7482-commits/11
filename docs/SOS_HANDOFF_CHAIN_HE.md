# SOS — Handoff Chain

P4/P5/P6 handoff is automatic and hash-bound.

P4 independent PASS receipt + APK SHA256 → `ci/p5_emulator_from_p4.sh` → P5 PASS receipt + same APK SHA256 → `ci/p5_to_p6_handoff.sh` → physical P6 preflight → carrier/SMS acceptance → final P6 receipt.

No stage may rebuild or substitute the APK.
