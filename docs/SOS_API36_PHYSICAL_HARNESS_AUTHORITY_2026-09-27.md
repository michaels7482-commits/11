# API36 PHYSICAL HARNESS AUTHORITY — 2026-09-27

Authority: GitHub Issue #11.

## ACTIVE / AUTHORIZED
Only this runtime collector is authorized for the NIGHT WORK WINDOW:
- `tools/api36_physical_night_collector_windows.ps1`
- exact serial: `R5CTB26VQ3R`
- exact model: `SM-S901E`
- Android API 36 only
- exact frozen APK SHA256 required
- revokes SEND_SMS before any app UI launch
- never invokes QuickHelpActivity / RED
- restores navigation/font/night/SEND_SMS in finally
- emits `COLLECTED_PENDING_VISUAL_REVIEW` only
- never auto-declares API36 FINAL PASS

## DEPRECATED / DO NOT EXECUTE
`tools/run_api36_physical_s22_windows.ps1`

Reason:
- it predates the stronger no-SMS safety barrier;
- it can emit a PASS-shaped receipt directly;
- it must not be used for final evidence.

The file is preserved for audit history only. It is not release-authoritative and must not be executed.

## FINALIZATION RULE
Night collection -> visual/runtime review -> fail-closed receipt construction -> `tools/check_api36_physical_receipt.py` -> only then may API36 FINAL be considered.
