# SOS רמזור — CANONICAL CONTROL ROOM HANDOFF

CONTROL ROOM STATUS: **THE CURRENT CHAT DECLARED BY MICHAEL ON 21.09.2026 ("כאן הצט הראשי") IS THE SOLE CANONICAL HUMAN CONTROL ROOM.**
PRIOR SOS CONTROL ROOMS: **RETIRED / READ-ONLY. DO NOT REPORT OR REQUEST WORK THERE.**

Machine routing:
- canonical Main Control automation is bound to the current chat declared by Michael on 21.09.2026;
- all older SOS Main Control automations bound to prior chats are disabled;
- GitHub repo + Issue #11 remain engineering truth only, not a human control room.

CONTROL ROOM STATUS: ACTIVE. The current SOS chat in which Michael ordered all SOS work to be centralized is the sole canonical human control room.

Activation rule now:
- read this file first;
- read GitHub Issue #11;
- do not ask Michael to repeat project state or post in any other SOS chat;
- continue from the exact gate/run/controller state below;
- prior chats/WORK/research remain read-only/subordinate evidence only;
- no future chat becomes canonical unless Michael explicitly transfers control again.

Updated: 2026-09-21
Purpose: single bootstrap for the canonical SOS control room. This file does not replace engineering truth in GitHub/Issue #11; it points every chat/WORK/agent to the same truth and prevents duplicate control rooms.

## LATEST P5 RECONCILIATION — 2026-09-21

- P4 remains CLOSED / VERIFIED PASS; frozen product and exact APK are unchanged.
- Historical canonical P5 run `35535437256` / job `106143507604` on controller `7de8f27dd971773c4a171dc8cedb0a8e46799650` was auto-cancelled before runner allocation at 2026-09-21T05:24:23Z.
- Root cause: candidate commit `d7d64116a6aaff31f7acbee9915df67af74248ca` matched a P5 push path; run `35564441440` entered the same concurrency group while `cancel-in-progress: true`, cancelling the older queued run.
- Current recovery P5 run: `35564441440`; job `106223370641`; controller `d7d64116a6aaff31f7acbee9915df67af74248ca`; status QUEUED; steps=null; artifacts=0; NO runtime evidence; NO PASS.
- Control defect is closed on the candidate branch: self-hosted P5 is now `workflow_dispatch` only and `cancel-in-progress: false`; candidate maintenance cannot auto-supersede/cancel an admissible P5 run.
- Canonical local one-click no longer starts/revives a self-hosted runner. If an SOS runner is already active it exits 41 rather than starting a duplicate local P5.
- Michael already launched the prepared local one-click once. Do not ask him to launch it again while that attempt may still be active.
- No new P5/P6/API36 evidence branch has been observed since that launch at the latest read-back.
- P6 and API36 remain locked until genuine P5 PASS on the exact promoted APK.
- No further P5 controller/executor mutation without fresh runtime evidence or a new evidence-backed defect.

## 0. Hierarchy / source of truth

Management/architecture role:
- `docs/SOS_PRINCIPAL_ARCHITECT_PRODUCT_CHARTER.md`

Management overview (does not replace Issue #11):
- `docs/SOS_OUTCOME_BOARD.md`
- `docs/SOS_OUTCOME_BOARD.json`

1. Engineering Source of Truth: private GitHub repo `michaels7482-commits/11`.
2. Canonical execution ledger / human-readable delta log: GitHub Issue #11.
3. Current canonical controller branch: `candidate/sos-integrated-2026-09-12`.
4. The current centralized SOS chat is the sole canonical human control room. All other SOS chats are retired/subordinate and must not receive operational requests or parallel management.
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

Final transfer snapshot — 2026-09-20:
- P4 = CLOSED / VERIFIED PASS.
- P5 = OPEN and remains the only engineering critical path.
- P6 = LOCKED until genuine P5 PASS on the exact promoted APK.
- Exact frozen source: `af6f71cc14e8721022f0e1aa442d11b9b4d52223`.
- Exact promoted APK SHA-256: `c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734`.
- Historical P5 run `35535437256` / job `106143507604` / controller `7de8f27dd971773c4a171dc8cedb0a8e46799650` was cancelled before runner allocation by the now-removed auto-supersede concurrency policy.
- Current recovery P5 run: `35564441440`.
- Current recovery job: `106223370641`.
- Current runtime controller: `d7d64116a6aaff31f7acbee9915df67af74248ca`.
- Runtime state: QUEUED, runner not allocated, steps=null, artifacts=0, therefore NO P5 runtime evidence and NO PASS.
- Controller FREEZE is active: no more P5 executor/controller mutations unless fresh runtime evidence or an evidence-backed Red Team defect requires it.
- GitHub and local one-click use the same shared fail-closed preflight:
  1. PowerShell AST parse;
  2. P5 harness structure oracle;
  3. full execution-lane policy;
  4. `bash -n` on the exact current harness;
  5. only then runtime.
- Local preflight failure is evidence-bearing (`P5_CONTROLLER_PREFLIGHT.txt`, exit 39).
- Historical local Windows attempts: three pre-emulator exit-32 runs; latest branch `evidence/sos-p5-local-20260920-181551`.
- Evidence transport/toolchain recovery was hardened: exact failure file, PowerShell transcript, source inventory, explicit per-file copy, Java 17+ validation, portable Microsoft OpenJDK 17 fallback, current checksum-pinned Android Command-Line Tools, and official Android CLI SDK-package repair failover.
- `app/src` drift from the frozen RC remained ZERO through the final controller hardening.

New Red Team P6 finding to carry forward:
- `android.permission.SEND_SMS` is dangerous + hard-restricted; P6 must not assume ordinary sideload + runtime grant is sufficient.
- Before any real P6 carrier SMS, add/verify an atomic physical-device preflight proving installer identity/route, actual SEND_SMS grantability/held state, and fail-closed behavior if permission cannot be held.
- This is P6-only work; it must not mutate or delay the frozen P5 product artifact.
- Do not send a real SMS in P5.

Governance:
- canonical role charter: `docs/SOS_PRINCIPAL_ARCHITECT_PRODUCT_CHARTER.md` on controller branch `candidate/sos-integrated-2026-09-12`;
- engineering truth: repo + Issue #11;
- Continuous Main Control and Evidence Red Team are subordinate autonomous arms;
- Studio Shmidt remains a separate project with a hard isolation firewall.

Immediate next-value order for the active control room:
1. fresh-read recovery run `35564441440` + any new evidence branches;
2. if genuine P5 evidence appears, validate exact receipt/hashes/visual bundle and only then declare P5 PASS;
3. after genuine P5 PASS, immediately prepare/execute P6 on the same APK, including the new installer/SEND_SMS hard-restricted permission proof;
4. complete same-APK Android 16/API36 compatibility before public release;
5. keep Visual RC/push/location separate from the frozen current release until their approval gates.

Human-only action rule:
- Michael already launched the canonical Windows one-click once; do not request another launch while it may still be active;
- the GitHub recovery run remains queued only while no trusted runner is allocated;
- do not create a second heavy runtime; prepare everything else first and continue all non-dependent work.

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

The current canonical SOS chat continues from this file + Issue #11. A future transfer requires Michael's explicit instruction.


## 7. Role charter inheritance
Every future SOS chat/WORK/automation inherits the Principal Software Architect + Lead Product Manager charter.
This means outcome ownership, fail-closed safety, extreme-condition analysis, decisive engineering choices, Red Team challenge, research-to-execution conversion, and minimal human burden.

## TRANSFER CHECKPOINT — 2026-09-21 (retiring temporary transfer chat)

Latest verified state transferred back to canonical main chat "רמזור הצאט":

- P4 remains CLOSED/PASS.
- exact frozen source: `af6f71cc14e8721022f0e1aa442d11b9b4d52223`.
- exact canonical APK SHA-256: `c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734`.
- historical P5 run `35535437256` / job `106143507604` was auto-cancelled before execution by the concurrency defect now closed.
- current recovery run `35564441440` / job `106223370641` is queued on controller `d7d64116a6aaff31f7acbee9915df67af74248ca`; no executed steps/artifacts/PASS.
- self-hosted P5 is now manual-only with auto-cancel disabled; do not create another runtime without fresh evidence.

P6 anti-stall repairs transferred:
- `9043de9c564721535c12f3c01672d9de36c99dee` — repaired malformed Windows pre-carrier status guards.
- `9d5bfbbc509a5f176d21d8806a7915d0f4cf0a4b` — restored/hardened P6 regression.
- `4f7d905f7c66b7c52d0afb667f3e2a1bcba296d3` — restored canonical P6 wrapper contract gate.
- `772579e052789ceda6f654049e6622203d3651c8` — connected P6/API36 regressions to canonical preflight.

API36 anti-stall repairs transferred:
- `ac138302443194d84555acfd679904ccb81c2613` — reconstructed corrupted Windows API36 executor and corrected portable-JDK selector.
- `14306c68c92d5259abb4734e6f47153d5c6b0a99` — hardened existing API36 execution-contract checker against structural corruption.
- `b15fb21d6faeb607995ecd81f1296e9100ea4e6c` — wired API36 execution-contract checker into canonical preflight.

Invariant:
- latest verification shows ZERO `app/src` / `app/build.gradle` drift from the frozen product source;
- Visual RC remains approval-only; 25-state package/button map remain required before product mutation;
- Location / Push / paired responders / Human ACK remain a separate future artifact;
- ZERO status-only cycles; P5 queue is a watched dependency, never a reason to idle the project.

Human routing:
- report only in the current chat declared by Michael on 21.09.2026 as the main SOS chat;
- all prior SOS control chats are retired/read-only and must receive no further SOS automation output;
- do not ask Michael to repeat anything already present in prior chats, Issue #11, or this handoff.



## CONTROL ROOM TRANSFER — 2026-09-21 07:16+03

Michael explicitly declared the current chat to be the canonical main SOS chat. The previous human control room is retired/read-only. A new hourly SOS Main Control automation is bound to the current chat, and the previously active Main Control automation bound to the older chat was disabled. Engineering truth remains GitHub repo `michaels7482-commits/11` + Issue #11; no product/runtime gate state was changed by this control-room transfer.


## EXTERNAL AI RECONCILIATION — 2026-09-21

Canonical supporting reconciliation:
- `docs/SOS_AI_RECONCILIATION_2026-09-21.md`
- Issue #11 remains the execution ledger / Source of Truth.

Final decisions:
- generic "all passed / production ready" report: REJECTED as release authority.
- Claude: PARTLY VERIFIED; independent P5 installed-APK re-hash was adopted inside the existing P5→P6 boundary; Claude's standalone validator was rejected as a second/weaker authority.
- Grok: provider research verified selectively against official sources.
- Current queued recovery job is self-hosted Windows, so hosted-minute quota is NOT the cause of its queue; it has no matching runner allocation.
- Local Windows exact-APK P5 remains primary and has already been launched once by Michael; do not request another launch.
- GitHub-hosted `ubuntu-24.04` x64 + KVM is a failover candidate only after the current/local lanes are conclusively unavailable; do not launch it in parallel.
- Canonical P5 remains API35. API36 remains the separate same-APK compatibility gate after genuine P5 PASS.
- Firebase Test Lab is supplementary smoke only, never P5 authority.
- No card/PAYG/public-repo workaround is authorized.

External AI intake rule:
every new AI handoff is automatically VERIFY -> CLASSIFY -> ADOPT/MODIFY/REJECT/PARK -> sync to Issue #11, without requiring Michael to repeat the instruction.


## FINAL AUXILIARY-CHAT CLOSURE — 2026-09-21 10:38+03

Michael instructed that every material delta from this auxiliary AI-intake/reconciliation chat be absorbed into all canonical roots before this chat is closed.

Transferred and locked:
- generic external "all passed / production ready" report classification;
- Claude handoff classification + accepted independent installed-APK re-hash hardening;
- Grok provider/executor research, with canonical corrections;
- current P5 runtime truth;
- executor ordering and single-heavy-lane policy;
- no-action rule for Michael;
- automatic future external-AI ingestion rule.

Canonical human routing after this checkpoint:
- sole human control room: the SOS main chat Michael declared on 2026-09-21 07:16+03 ("רמזורר");
- this auxiliary chat is RETIRED / READ-ONLY after transfer;
- no future SOS status, decisions, blockers, or outputs should be rooted here;
- Issue #11 + this handoff + Outcome Board + AI Reconciliation document carry the durable state into the main chat;
- Michael must not be asked to repeat anything transferred here.

Engineering truth at closure:
- P4 CLOSED/PASS;
- P5 OPEN;
- P6/API36 locked pending genuine P5 PASS;
- exact frozen source `af6f71cc14e8721022f0e1aa442d11b9b4d52223`;
- exact APK `c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734`;
- recovery run `35564441440` / job `106223370641`: queued, no runner/steps/artifacts/runtime evidence at last verified read;
- no rebuild, no RC replacement, no false PASS.


## CONTROL ROOM RETIREMENT — 2026-09-21 14:23+03

Michael explicitly instructed: close this chat completely; the active SOS main conversation is in another chat.

This chat is now **RETIRED / READ-ONLY**:
- do not continue SOS work here;
- do not report PASS/status/blockers here;
- do not ask Michael to repeat context here;
- all continuation must occur only in the active SOS main chat designated by Michael.

Durable transfer checkpoint at retirement:
- candidate head verified: `827639f768c4d5d59bad3322bf01404d1f4741de`;
- P4 remains CLOSED/PASS;
- frozen source remains `af6f71cc14e8721022f0e1aa442d11b9b4d52223`;
- exact canonical APK remains `c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734`;
- recovery self-hosted P5 run `35564441440` / job `106223370641` remains QUEUED with no runner/steps/artifacts and no P5 PASS;
- no P5 PASS evidence branch, no P6 evidence branch and no API36 evidence branch observed at final read-back;
- latest P5 runtime/final-acceptance separation is present:
  - `bed55f1ef410dc092fb963b681fd8edaa68b4f0d` — runtime-only receipt-contract mode;
  - `61ae75a6cc21d7cb8ee9d354c5e01f05e7496c66` — runtime stops at pending-visual boundary rather than falsely claiming final PASS;
  - `f6837d3fed89a2450bf87baf932628b856b08b60` — harness structure gate locks runtime-vs-final separation;
- subsequent controller hardening is present through head `827639f768c4d5d59bad3322bf01404d1f4741de`, including serialized heavy-lane ownership / KVM fallback boundary work;
- two recent `P5 harness static integrity` workflow runs failed before usable step/log evidence was available via the connector; treat that as OPEN controller/static-integrity work in the main chat, not as P5 runtime evidence and never as PASS;
- final compare against frozen product source shows ZERO `app/src` / `app/build.gradle` drift.

Continuation rule for the active main chat:
1. fresh-read Issue #11 + this handoff + current candidate head;
2. reconcile the failed static-integrity workflow before any hosted-KVM execution;
3. preserve one heavy P5 lane only;
4. no rebuild/substitute APK;
5. genuine P5 PASS only after runtime + hash-bound visual review + durable evidence;
6. then same-APK P6 physical/SIM + API36 compatibility;
7. keep Visual RC/product mutation blocked until explicit visual approval.

This retirement checkpoint supersedes any earlier statement naming this chat as canonical.
