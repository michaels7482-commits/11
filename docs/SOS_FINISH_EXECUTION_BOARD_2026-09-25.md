# SOS — FINISH EXECUTION BOARD
Date: 2026-09-25
Authority: GitHub Issue #11 remains project Source of Truth.
Scope: execution plan only; never replaces Issue #11.

## Frozen identity — NEVER MUTATE
- source: `af6f71cc14e8721022f0e1aa442d11b9b4d52223`
- APK SHA256: `c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734`
- no rebuild / re-sign / substitution
- hardware acceleration only; no software emulation

## Definition of FINISHED
1. P5 FINAL PASS remains valid and closed.
2. P6 same frozen APK passes on physical S22 + carrier with exactly one authorized real event and recipient confirmation.
3. API36 same frozen APK passes hardware-accelerated runtime compatibility checks with durable evidence.
4. Release Truth is complete and internally consistent.
5. Final UI Gate package is complete, runtime-captured/inspected, and Michael's explicit visual approval gate is satisfied before any new visual release candidate replaces frozen product truth.
6. No unresolved blocker is silently downgraded to PASS.

## Staircase / milestones

### K0 — CONTROL/TRUTH LOCK — DONE
- P5 canonical FINAL bundle fixed at run 35842211123 / evidence commit ed874f1011c346b844c0e524d36fa99f309e1df4.
- stale historical P5 owner must never relaunch.

### K1 — P6 PRE-CARRIER — DONE / CARRIER ACCEPTANCE PARKED
Already evidenced:
- physical S22 previously acquired and authorized;
- exact frozen APK staged and re-hashed;
- physical device + SIM + installer identity + SEND_SMS held verified;
- durable truth remains PARTIAL_PASS.
Only open P6 item:
- `PHYSICAL_CARRIER_SMS_ACCEPTANCE` — exactly one user-authorized RED action + recipient confirmation.
Temporary S22-only rule: no desktop/USB request before 2026-09-28.

### K2 — FINAL UI STATIC/CONTRACT PACKAGE — NEAR-CLOSED
Current isolated branch: `ui/post-frozen-accessibility-2026-09-24`
Current head: `39f5c85e45999e370be951c9e276d503d726b55a`
Closed:
- compact `קשר עכשיו` flow;
- WhatsApp chat/video/call truthful handoff;
- validated WhatsApp Call Link rule;
- RTL/accessibility contract;
- 200% font + dark-mode requirements encoded;
- mockup board / visual boundary / build and contract gates previously PASS.
Open:
- real hardware API36 runtime capture + inspection;
- Michael explicit visual approval when the runtime package is genuinely ready.

### K3 — API36 HARDWARE RUNTIME — ACTIVE
Prepared:
- hardware-only graphics recovery commit `724575578cfdf035138057c48d5b7247ffcc9960`;
- machine-readable recovery gate `4e1984d2bc0c063ce7c34ef42b392043d136254a`.
- hardware-only Windows controller commit `43dcbc6ce17ef475c6567caa26af2a6be2087d16` with `-gpu host -accel on -cores 3` and software-renderer rejection.
- hardware-only controller contract test commit `39f5c85e45999e370be951c9e276d503d726b55a`.
Known failed approaches:
- host Vulkan incompatibility;
- host OpenGL/QEMU path did not reach ADB.
Never use:
- SwiftShader / software GPU;
- `-accel off`;
- emulator evidence as substitute for P6 physical evidence.
Success:
- WHPX/hardware acceleration positive;
- API36 device reaches ADB;
- same exact frozen APK installed/rehashed;
- gestures + 3-button nav, Predictive Back, edge-to-edge, dark, 200% font;
- no crash/ANR and no real SMS;
- hash-bound runtime visual evidence.

### K4 — RELEASE TRUTH — PREPARE NOW, CLOSE AFTER K1+K3
Prepare all non-carrier fields in advance.
Final PASS only after P6 + API36 durable receipts agree on exact frozen identity.

### K5 — FINAL UI GATE — CLOSE LAST
Required evidence package:
- factual interaction map;
- required 25-state board;
- visual preview + runtime captures;
- accessibility and truthful-contact checks;
- explicit separation between frozen P6 artifact and post-frozen candidate.
No silent product promotion.

## Execution routing each run
1. fresh-read Global Root + Issue #11;
2. reconcile frozen identity and open gate;
3. one bounded Remote health probe;
4. execute highest-value unblocked milestone;
5. if one lane blocks, move immediately to another;
6. read-back/QC every mutation;
7. record only material delta in Issue #11.

## Human burden rule
Until Monday 2026-09-28: zero desktop requests.
After expiry: the intended human action is reduced to the minimum physical P6 carrier step only after all machine-side preparation is reverified.
