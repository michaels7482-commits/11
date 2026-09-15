# SOS — מטריצת מוכנות מקבילה P4/P5/P6

מטרה: למנוע זמן מת לאחר מעבר שער. אין כאן עקיפה של תלות השערים; יש pre-stage בלבד.

## P4 — ACTIVE EXECUTION GATE
Owner: EXECUTION/BUILD + QA/EVIDENCE.

מוכן מראש:
- exact RC identity + root tree
- source checkpoint/capsule
- canonical build bootstrap
- Android toolchain contract
- universal P4 verifier
- independent retrieval verifier
- provider artifact normalization

חסר עד PASS:
- executor genuine Linux x86_64 / supported macOS
- same-run canonical APK+AAB evidence
- independent retrieval PASS

## P5 — PRE-STAGED, BLOCKED ON P4 PASS
Owner: P5 READINESS.

מוכן מראש:
- `ci/p5_emulator_from_p4.sh`
- hash-bound P4 APK intake
- no-rebuild policy
- install/launch checks
- one-press/safety checks
- permissions/fallback checks
- crash/log review
- receipt contract for P6 handoff

שער פתיחה:
- P4 independent receipt with promotionEligible=true
- exact APK SHA256 binding

## P6 — PRE-STAGED, BLOCKED ON P5 PASS
Owner: P6 READINESS.

מוכן מראש:
- `ci/p6_physical_from_p5.sh`
- `ci/p5_to_p6_handoff.sh`
- `ci/p5_receipt_contract_check.sh`
- physical-device rejection of emulator-like targets
- SIM READY preflight
- exact APK hash binding
- install/launch + crash/ANR check
- fail-closed carrier/SMS physical acceptance boundary

שער פתיחה:
- P5 receipt PASS + p5Pass=true
- same APK SHA256
- one authorized physical Android device
- SIM/carrier available

## Parallel work rule
P5/P6 teams may improve checks, receipts, fixtures, scripts, documentation, device-detection logic and test harnesses while P4 is open, provided they do not:
- claim PASS,
- create alternate APK/AAB,
- mutate frozen product RC,
- bypass prior gate,
- consume paid/card resources.

## Immediate transition rule
P4 PASS → P5 starts immediately on the hash-bound APK.
P5 PASS → P6 starts immediately on the same hash-bound APK.
No management handoff delay is permitted.
