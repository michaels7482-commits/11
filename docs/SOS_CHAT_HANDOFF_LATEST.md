# SOS רמזור — CANONICAL CHAT HANDOFF

Updated: 2026-09-20
Purpose: single bootstrap for the next canonical SOS chat. This file does not replace engineering truth in GitHub/Issue #11; it points every chat/WORK/agent to the same truth and prevents duplicate control rooms.

## 0. Hierarchy / source of truth

Management/architecture role:
- `docs/SOS_PRINCIPAL_ARCHITECT_PRODUCT_CHARTER.md`

Management overview (does not replace Issue #11):
- `docs/SOS_OUTCOME_BOARD.md`
- `docs/SOS_OUTCOME_BOARD.json`

1. Engineering Source of Truth: private GitHub repo `michaels7482-commits/11`.
2. Canonical execution ledger / human-readable delta log: GitHub Issue #11.
3. Current canonical controller branch: `candidate/sos-integrated-2026-09-12`.
4. Current chat is being retired. The next SOS chat becomes the sole human control room once opened.
5. All prior SOS chats, branches, research arms, automations and WORK continuations are subordinate inputs only. They must not create a competing ROOT/MASTER/CORE.
6. WORK/continuation files are execution aids only; they never override GitHub truth.
7. Continuous execution process is defined by `docs/SOS_CONTINUOUS_EXECUTION_PROTOCOL.md`; it defines process only and never replaces Issue #11 as execution truth.

## 1. Current gate state

- P4 = CLOSED / VERIFIED PASS.
- P5 = OPEN and is the only engineering critical path.
- P6 = LOCKED until valid P5 PASS receipt exists for the exact same APK.
- Release readiness also requires a same-exact-APK Android 16 / API 36 compatibility acceptance. This is additive: it does not replace or weaken P5 API35 or P6 physical/SIM.

Current immutable RC:
- ref: `build/sos-rc-2026-09-18-af6f71cc14e8721022f0e1aa442d11b9b4d52223`
- SHA: `af6f71cc14e8721022f0e1aa442d11b9b4d52223`
- tree: `f9876a3bdf54a40a4db5e030995915c23f3bd1ea`

Exact promoted artifacts:
- APK SHA-256: `c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734`
- AAB SHA-256: `c16610450c9b88d041978e00064a65ebda7a021f2eb3aa30377e6657923176a7`
- artifact branch: `artifacts/sos-local-p4-af6f71cc14e8721022f0e1aa442d11b9b4d52223`
- independent evidence branch: `evidence/sos-p4-independent-af6f71cc14e8721022f0e1aa442d11b9b4d52223`

P4 evidence already verified:
- canonical build PASS
- 77/77 gate PASS
- APK+AAB built
- same-run reproducibility PASS
- Build Tools 36.0.0
- APK signature PASS
- permissions PASS
- no unexpected native libs
- 16KB alignment PASS
- schema-v3 artifact verification PASS
- AAB UNSIGNED_VERIFIED
- fresh no-rebuild independent retrieval PASS

Do not rebuild or substitute the APK for P5/P6.

## 2. Canonical P5 contract

Current canonical P5 harness on controller:
- `ci/p5_emulator_from_p4.sh`
- current blob: `73c8344e18f8b728c42c2d3ec093e956c8375081`

P5 PASS requires:
- exact P4 APK hash; no rebuild substitution
- Android 15 / API 35 emulator
- separate pre-release compatibility extension on Android 16 / API 36 for the same exact APK (after canonical P5; may proceed alongside/after P6, but must close before public release)
- install exact APK, pull installed APK back, prove identical hash
- exported LauncherActivity only; internal activities remain non-exported
- user-visible setup flow through real UI
- create/persist one private test target
- verify RED selects that exact private target
- prove SEND_SMS denied before RED and before send-capable interaction
- denied direct-SMS path must degrade to user-mediated SMS composer
- exact canonical target + exact prepared message
- no real SMS/direct-dispatch marker
- accessibility large-font + dark-mode acceptance
- unexpected sensitive permissions absent
- fatal crash absent
- valid schema-v1 P5 receipt
- realSmsSent=false

Product security rule:
- Do not weaken Activity export/security rules to make P5 easier.
- A test that tries to launch internal MainActivity directly is a harness defect, not a product requirement.

## 3. Current runtime/executor truth

Fresh canonical runtime state from 2026-09-20:
- P4 remains CLOSED/PASS.
- P5 remains OPEN and is the only engineering critical path.
- P6 remains LOCKED until valid P5 PASS on the exact promoted APK.
- Exact APK SHA-256 remains `c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734`.
- Prior run `35514217447` / job `106087299104` was cancelled before runner allocation with steps=null and produced no runtime evidence.
- Current canonical self-hosted run `35535437256` / job `106143507604` is QUEUED at runtime controller `7de8f27dd971773c4a171dc8cedb0a8e46799650`; runner not allocated, steps=null, and no artifact/runtime evidence.
- Run `35535437256` is the single authoritative runtime lane. Do not dispatch a duplicate while it remains queued.
- The repaired harness is guarded by `tools/check_p5_harness_structure.py` before emulator execution; branch HEAD `0747f1a66a76ee7c02010e32986dc41731730068` only adds the hosted static integrity workflow.
- Three real local Windows attempts reached the controller and failed pre-emulator with exit 32. The latest evidence branch is `evidence/sos-p5-local-20260920-181551`; it proved the evidence branch still transported only the pointer, so the exact sdkmanager root cause was not yet preserved. These are infrastructure/toolchain failures, not product failures.
- Local evidence branches exist for all three recorded local attempts.
- Failed-run evidence persistence is hardened again: every local failure writes `P5_FAILURE.txt`, starts `P5_WINDOWS_TRANSCRIPT.log`, inventories the P5 evidence source, and copies each diagnostic file explicitly rather than relying on wildcard transport.
- Prerequisite failure evidence is now persisted before emulator startup, so exit-30 prerequisite failures create durable evidence instead of disappearing.
- sdkmanager diagnostics capture Java/JBR source, Google repository reachability, package visibility, list/install exit codes and verbose output.
- Windows P5 accepts only Java 17+ from PATH/JBR; if unavailable it uses a checksum-verified portable Microsoft OpenJDK 17 fallback for sdkmanager only. No product-build JDK dependency.
- Research correction: `sdkmanager` itself remains the current official package manager inside Android SDK Command-Line Tools; the deprecated item is the legacy SDK Tools package.
- Command-Line Tools resolution prefers `latest`, then the pinned current `sos-current-15859902`, then generic versioned installs.
- A checksum-pinned current official Android Command-Line Tools fallback exists under `cmdline-tools/sos-current-15859902`, uses only the existing `android-sdk-license`, and forbids automatic `--licenses`.
- Official Android CLI is available as an additional SDK-package repair failover before Java/sdkmanager; it does not replace the classic Windows emulator acceptance path.
- Official Android metadata confirms `system-images;android-35;google_apis_playstore;x86_64` exists.
- Receipt contract now rejects any alternate self-consistent source/APK identity and requires the exact frozen RC/APK.
- Receipt now binds actual `roKernelQemu=1` and `androidSdk=35`, and requires explicit `checks.anr=ABSENT`.
- Visual evidence now binds observed `font_scale=2.0` and `Night mode: yes` through `P5_VISUAL_STATE.txt`; claimed-only large-font/dark state is rejected.
- Canonical readiness is maintained in `docs/P5_RUNTIME_READINESS.json` on the controller branch.
- One further local execution is admissible only because the execution/evidence capability materially changed.
- The single reduced human-only action remains launching the canonical one-click on Windows once; do not repeatedly ask for it.
- Product source/RC/APK remain frozen; no current visual/future architecture work may mutate them.
- Full static controller preflight is now mandatory before runtime: PowerShell AST parse, harness structure oracle, execution-lane policy, and `bash -n` on the exact harness blob.
- GitHub workflow and local one-click invoke the same shared canonical preflight; local preflight failure is persisted as evidence before exit.
- Controller freeze: no further P5 executor mutation until fresh runtime evidence or a new evidence-backed Red Team defect.
- Continuous execution protocol: `docs/SOS_CONTINUOUS_EXECUTION_PROTOCOL.md`.

## 4. P5 tooling hardening already completed

Do not redo these unless fresh evidence proves regression:
- exact promoted/P4/installed APK hash identity
- dynamic SMS SENDTO handler detection
- ordered SEND_SMS-denial checkpoints:
  - P5_SEND_SMS_PRECONDITION.txt
  - P5_SEND_SMS_PRE_RED.txt
  - P5_SEND_SMS_PRE_SEND.txt
- P6 handoff requires those denial proofs
- stale P6 handoff bypass closed
- P5 harness enters only via Launcher/UI
- real SMS prohibited in P5
- current receipt contract hardened
- P6 handoff regression gate restored and executable; it locks the current QEMU/API35/no-ANR receipt requirements
- duplicate-run/admissibility checks hardened

## 5. Management policy

NO-STANDBY is mandatory.

Atomic execution:
1. fresh sync
2. one small action
3. observe result
4. checkpoint/persist evidence
5. continue

WIP:
- one engineering critical path
- at most one bounded blocker-removal support item

Research:
- targeted deep research at start of workday and before major gate transitions
- research after two same-root-cause failures
- research before product-code changes caused by test failures
- official Android/GitHub/provider docs first
- research must change execution; no research theater

Anti-loop:
- after two failures with same root cause, freeze that lane until capability delta
- no blind reruns
- no paid/card/PAYG/public-repo route
- no duplicate control-room truth
- no P6 before valid P5 receipt
- no reopening P4 without evidence that P4 evidence itself is invalid

## 5A. Final Visual RC approval arm

This arm is NON-PRODUCT until Michael explicitly approves the visual direction.
It must not mutate the frozen APK or current `app/src`.

Canonical visual-preparation files:
- `docs/SOS_CURRENT_UI_INTERACTION_MAP.md` — factual map of frozen RC screens/actions.
- `docs/SOS_FINAL_VISUAL_RC_APPROVAL_SPEC.md` — proposed visual approval contract.
- `docs/SOS_UI_INTERACTION_MAP_V1.json` — machine-readable current/planned interaction graph.

Locked visual requirements before any product change:
- show complete screen/state coverage, including failures;
- show exactly what every button does and where it leads;
- light + dark + 200% font review;
- always-available writing path in the proposed Visual RC;
- writing must not dispatch automatically;
- one-tap RED target/message semantics must remain deterministic;
- no current screen/state may silently disappear in a redesign.

Only after Michael approves the visual board may a new Visual RC change `app/src`.
That future product change must restart P4 -> P5 -> P6 on its new APK.
Known next-RC gap from the 2026-09-20 deep audit:
- `QuickHelpActivity` declares configuration handling but has no explicit `onConfigurationChanged` implementation; resolve only in the approved next product RC and rerun the full gates.

## 5B. Future Push + Location arm

NON-PRODUCT / NOT IMPLEMENTED.
Canonical planning:
- `docs/SOS_FUTURE_PUSH_LOCATION_ARCHITECTURE.md`
- `docs/SOS_FUTURE_PUSH_LOCATION_READINESS.json`

Locked direction:
- Push supplementary only; core SOS works if notification permission is denied.
- Location only on explicit user action and foreground-only by default.
- coarse-first; precise optional.
- background location forbidden under current intent.
- RED must not wait on a new location permission dialog.
- implementation blocked until Visual RC + data-flow + privacy approval.
- any implementation creates a new APK and restarts P4 -> P5 -> P6.

## 6. Chat / WORK synchronization rule

For every active SOS chat, WORK continuation, research arm or automation:
- read Issue #11 and this handoff first
- never promote local/stale chat claims over current GitHub evidence
- write meaningful decision-changing deltas to Issue #11
- persist durable execution outputs before leaving a volatile runtime
- do not require Michael to repeat project state already present in canonical sources
- simple user reporting only: מוכן / לא מוכן / מה נסגר / מה נשאר

The next canonical SOS chat should start from this file + Issue #11 and continue P5 immediately.


## 7. Role charter inheritance
Every future SOS chat/WORK/automation inherits the Principal Software Architect + Lead Product Manager charter.
This means outcome ownership, fail-closed safety, extreme-condition analysis, decisive engineering choices, Red Team challenge, research-to-execution conversion, and minimal human burden.
