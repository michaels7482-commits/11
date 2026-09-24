# SOS רמזור — OUTCOME BOARD

## CURRENT OVERRIDE — 2026-09-24
This section supersedes stale status lines retained below for history. Issue #11 remains authoritative.

- Frozen release: source `af6f71cc14e8721022f0e1aa442d11b9b4d52223`; APK SHA256 `c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734`.
- P4: PASS / CLOSED.
- P5: FINAL PASS / CLOSED on run `35842211123`. Older queued/heavy-owner entries below are historical only.
- P6: PARTIAL_PASS; only one consenting carrier acceptance event plus recipient confirmation remains.
- Temporary S22-only mode is active through 2026-09-27 inclusive; the physical P6 carrier action is PARKED until 2026-09-28. Do not request desktop/USB/ADB actions from Michael during this window.
- API36: same exact APK after P6; hardware acceleration and host GPU required. Software GPU/emulation paths are forbidden.
- Final UI/post-frozen work stays isolated on `ui/post-frozen-accessibility-2026-09-24` and must not alter the frozen P6 artifact.
- Remote Windows is the preferred execution lane when live command/read succeeds. Keep one runner, one canonical P6 watcher, and no duplicate P5.
- Current work order: truth/continuity -> Final UI coverage -> hardware-only API36 readiness -> release truth preparation -> resume P6 physical carrier from fresh evidence on/after 2026-09-28.

Updated: 2026-09-24
Role: management view only. GitHub Issue #11 remains the engineering/execution ledger.

## ROOT OUTCOME
A reliable SOS product with verified current release, explicit visual approval before redesign, and future Push/location only through a separate privacy-reviewed release.

## Lane A — Current release
### P4
Status: CLOSED / PASS
Frozen source:
`af6f71cc14e8721022f0e1aa442d11b9b4d52223`
Exact APK:
`c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734`

### P5
Status: OPEN
Current recovery self-hosted run:
- run 35626407788
- job 106421740566
- queued
- labels [self-hosted, Windows, X64]
- runner_id=0
- steps=[]
- artifacts=[]
- no evidence/sos-p5-runtime-* branch yet
- controller 5c852e4d111f23ee7d172e9ebc82576e56619ad6
- exact frozen source/APK unchanged
- no duplicate heavy P5 may be created while this run is queued/running

Closed blocker-removal work:
- research correction locked: `sdkmanager` itself is not deprecated; the deprecated component is the old SDK Tools package;
- failed-run diagnostics persistence;
- prerequisite failures are persisted before emulator startup;
- exact local failure reason + transcript are written before exit;
- evidence transport inventories and copies diagnostic files explicitly without wildcard loss;
- Java 17+ validation for sdkmanager;
- portable Microsoft OpenJDK 17 checksum-verified fallback when PATH/JBR is unavailable;
- newest installed command-line-tools selection;
- current checksum-pinned official Android Command-Line Tools 15859902 fallback;
- official Android CLI SDK-package repair failover before Java/sdkmanager fallback, while classic emulator acceptance remains authoritative on Windows;
- single-heavy-lane ownership: local one-click passively detects an existing SOS runner and never revives one;
- exact frozen RC/APK identity enforced in receipt contract;
- grant-all install semantics forbidden;
- hash-bound visual review fail-closed;
- observed visual-system state (font_scale=2.0 + Night mode: yes) is receipt-bound and hash-bound;
- full controller preflight now parses PowerShell, runs structure + execution-lane policy, and runs `bash -n` before emulator work;
- GitHub and local one-click now call one shared canonical preflight and local preflight failure is evidence-bearing.

Latest local evidence:
- `evidence/sos-p5-local-20260920-181551` = exit 32, diagnostic-only, pointer-only transport; no P5 PASS.
- this exposed an evidence-transport gap, now closed by exact failure/transcript/inventory capture.

CONTROLLER FREEZE:
- concurrency defect was a fresh evidence-backed control defect and is now repaired;
- no further P5 executor/controller commits until fresh runtime evidence or another new evidence-backed defect.

Next runtime action:
- keep run 35564441440 as the sole queued GitHub recovery lane while no runner is allocated;
- Michael already launched the prepared Windows one-click once; do not ask him to launch it again;
- observe durable local evidence if it appears, and do not create another heavy runtime.

### P6
Status: LOCKED until genuine P5 PASS.
Preparation work already done:
- corrupted handoff preparer reconstructed;
- structural corruption regression added;
- same APK / ordered SEND_SMS denied / physical+SIM requirements preserved.

### Android 16 / API 36 same-APK compatibility
Status: LOCKED until genuine P5 PASS; REQUIRED before public release.
- additive to canonical API35 P5, never a substitute;
- uses the exact promoted APK with no rebuild;
- must cover targetSdk 36 behavior, predictive back, safe areas, gesture navigation and 3-button navigation;
- may execute alongside/after P6 once P5 unlocks, but release readiness remains blocked until PASS.

## Lane A2 — Public release readiness
Status: PREPARED / BLOCKED UNTIL ACCEPTANCE + EXTERNAL PLAY EVIDENCE

Closed preparation work on 2026-09-21:
- current Play policy package static consistency checker + hash-bound receipt;
- signed-release evidence validator requires exact Play-policy bytes;
- signed-release controller and frozen-product checkout are separated;
- product build is bound to the immutable frozen RC source, not the moving controller branch;
- canonical P4 APK is independently materialized and SHA-verified before signed-APK semantic-equivalence proof;
- signed APK equivalence must pass before signed evidence can be uploaded;
- Play App Content readiness explicitly tracks Ads, App access, Target audience, IARC content rating, Health apps declaration, Data Safety, privacy URL/contact, SEND_SMS declaration, signing evidence and developer-account/testing requirements.

Still external/unclosed:
- public HTTPS privacy URL + privacy inquiry/contact mechanism;
- explicit target-audience decision;
- Health apps declaration answer;
- IARC content rating;
- Play Console declarations/approvals and signing fingerprints;
- account-specific production/testing eligibility;
- P5/P6/API36 runtime acceptance.

No signed-distribution evidence can substitute for P5/P6/API36 acceptance.

## Lane B — Final Visual RC
Status: PREPARED FOR MICHAEL APPROVAL / NO PRODUCT MUTATION

Durable sources:
- `docs/SOS_CURRENT_UI_INTERACTION_MAP.md`
- `docs/SOS_FINAL_VISUAL_RC_APPROVAL_SPEC.md`
- `docs/SOS_UI_INTERACTION_MAP_V1.json`
- `docs/SOS_FINAL_VISUAL_RC_READINESS.json`

Gate:
- full screen/state coverage;
- exact button destinations;
- light/dark/200%;
- always-available writing path;
- writing never auto-dispatches;
- RED one-tap semantics remain deterministic;
- no current state silently disappears.

After explicit visual approval:
new product change -> new APK -> P4 -> P5 -> P6 -> API36 compatibility before release.

Known next-RC defect to resolve:
- QuickHelpActivity configuration-change ownership must be implemented or the manifest declarations reduced; then rerun the full gate chain.

## Lane C — Future Push + Location
Status: ARCHITECTURE PREPARED / NOT APPROVED / NOT IMPLEMENTED

Durable sources:
- `docs/SOS_FUTURE_PUSH_LOCATION_ARCHITECTURE.md`
- `docs/SOS_FUTURE_PUSH_LOCATION_READINESS.json`

Locked architecture:
- Push supplementary only;
- core SOS works when notifications denied;
- location explicit-action and foreground only;
- coarse-first;
- precise optional;
- background location forbidden;
- no location dependency for RED;
- any implementation is a new RC and restarts P4->P5->P6.

Blocked until:
1. Final Visual RC approval;
2. exact data-flow approval;
3. privacy threat model approval.

## Lane D — Governance / continuity
Status: ACTIVE
- Principal Architect / Product Lead charter: `docs/SOS_PRINCIPAL_ARCHITECT_PRODUCT_CHARTER.md`
- safety posture: fail-closed / no false PASS / recovery / evidence-first;
- extreme-condition and emergency-UX review are mandatory for product changes;
- decisive route selection replaces generic option dumping.
- `docs/SOS_CONTINUOUS_EXECUTION_PROTOCOL.md`
- SOS — Continuous Main Control automation enabled.
- State machine: SYNC -> EXECUTE/REMOVE_BLOCKER -> VERIFY -> PERSIST -> ADVANCE.
- No status-only runs.
- No blind third retry after two same-root failures.
- No paid/card/PAYG/public-repo workaround.
- Current SOS chat is sole human control room.
- Issue #11 remains canonical execution ledger.

## Lane E — Repository cleanup
Status: CLEANED / NO OPEN SOS RELEASE-IRRELEVANT DRAFTS

Closed as superseded/historical:
- #16 Safety: recover SMS dispatch outcome across process death — absorbed/evolved in frozen RC.
- #17 P4 exact-RC permission/provenance — obsolete after later P4 PASS/freeze.
- #19 Peer human-support integration — divergent pre-freeze product branch; any future peer-support redesign must enter after Visual RC approval as a new product RC.
- #25 historical P4 integration candidate — explicitly superseded.
- #28 SHMIDT AI ONE boundary docs — closed/deferred 2026-09-21; documentation/operator tooling only, never merged into the active SOS release. Branch/history preserved for possible future work after the current release gates close.

Rule:
No closed superseded/deferred PR may be reopened/merged into the frozen release without a new explicit product decision.
SHMIDT AI ONE remains external documentation/operator tooling only and may not alter SOS runtime.

## Lane F — Paused/excluded
- Email monitoring: PAUSED until explicit new request.
- Studio Shmidt: separate project; never mix into SOS control.
- Old SOS chats/WORK arms: subordinate inputs only.

## NEXT-VALUE ORDER
1. Obtain genuine P5 runtime evidence on exact APK.
2. If P5 PASS -> immediate P6 physical/SIM same APK.
3. Close Android 16 / API36 same-APK compatibility before public release.
4. While runtime is blocked: finish Visual RC approval materials and repository risk cleanup.
5. After visual approval only: implement new visual product RC and rerun full gates.
6. Push/location implementation only after visual + data-flow + privacy approvals.


## HUMAN CONTROL ROOM
Status: ACTIVE / SINGLE CONTROL ROOM.

- The current centralized SOS chat is the sole canonical human control room.
- Michael is not asked to post, repeat, confirm, or manage work in any other SOS chat.
- Older SOS chats/WORK/research are read-only/subordinate evidence inputs only.
- GitHub + Issue #11 remain engineering/execution truth, not a second human control room.
- Any future control-room transfer requires Michael's explicit instruction.

Current runtime snapshot:
- P5 recovery run 35564441440 / job 106223370641;
- runtime controller d7d64116a6aaff31f7acbee9915df67af74248ca;
- queued, no steps/artifacts/runtime evidence;
- previous run 35535437256 was cancelled by the now-removed auto-supersede policy before runner allocation;
- self-hosted workflow is manual-only / cancel-in-progress=false;
- controller freeze active;
- P4 PASS / P5 OPEN / P6 LOCKED;
- exact APK unchanged.


## Lane G — External AI reconciliation
Status: ACTIVE / DEDUPLICATED

Canonical supporting document:
- `docs/SOS_AI_RECONCILIATION_2026-09-21.md`

Decisions:
- Generic production-ready report: rejected as release evidence.
- Claude: one new evidence-hardening idea adopted — independent re-hash of the P5 installed APK at P6 handoff; no second validator authority.
- Grok: official-source provider research retained, but adapted to the existing gate design.
- Current self-hosted recovery queue is not caused by hosted-minute quota; no matching self-hosted runner is allocated.
- Local Windows exact-APK lane remains primary; Michael already launched once.
- Hosted Linux `ubuntu-24.04` + KVM is failover-only and must preserve the canonical API35 P5 contract.
- API36 remains a separate post-P5 same-APK compatibility gate.
- Firebase Test Lab may provide supplementary API36 smoke only.
- No duplicate heavy runtime, paid/card route, public repo, rebuild, or new RC.

Automation rule:
all future external-AI handoffs are ingested automatically as advisory input, deduplicated against current repository truth, and written to Issue #11 only when they materially change execution.


## AUXILIARY CHAT RETIREMENT — 2026-09-21 10:38+03

- External-AI intake/reconciliation from this auxiliary chat is fully absorbed into canonical roots.
- This chat is now RETIRED / READ-ONLY.
- The sole human control room remains the SOS main chat declared by Michael on 2026-09-21 07:16+03 ("רמזורר").
- Future AI handoffs go directly through the main control process: VERIFY -> CLASSIFY -> ADOPT/MODIFY/REJECT/PARK -> Issue #11 sync.
- No user repetition is required.

## Lane H — Multi-arm execution fabric
Status: ACTIVE / 90%+ SOS PRIORITY

Single scheduling authority: Main Control.

Arms:
- A CONTROL/TRUTH — Issue #11 + current run/evidence + handoff/outcome state.
- B EXECUTOR/RUNTIME — sole heavy P5 run 35626407788 / job 106421740566.
- C EVIDENCE/VISUAL/FINAL — exact-source/APK/install rehash/API35/acceleration/dark+200%/fallback/realSmsSent=false + real PNG/XML/state.
- D P6 PHYSICAL/CARRIER — locked until genuine P5 FINAL PASS.
- E API36 COMPATIBILITY — same exact APK, locked until genuine P5 FINAL PASS.
- F SECURITY/PRIVACY/RED TEAM — static/evidence hardening only; no frozen product mutation.
- G RELEASE/DISTRIBUTION READINESS — signing/equivalence/Play/privacy declarations, never runtime substitute.
- H EXTERNAL CAPABILITY/RESEARCH — official web + Drive + Gmail + connected apps/plugins; every result APPLY/PARK/REJECT.

Tool routing:
- GitHub = engineering/source/run/evidence/Issue authority.
- Drive = continuity/recovery/research mirror.
- Gmail = existing account/auth/provider evidence only.
- Web = current official capabilities/policy.
- Connected apps/plugins = authorized execution/remote-control capability.
- Automations = orchestration only.

Current external capability delta:
- Remote Desktop Commander is available but not yet connected. Once connected, it becomes the preferred direct Windows/runner execution arm.
- Firebase Test Lab remains supplementary only unless its exact no-cost path can satisfy the canonical acceptance contract; it never weakens P5.

Daily loop:
P5 FINAL -> P6 physical -> API36 -> release truth.
Repeated QUEUED state is never a reason to idle while F/G/H have safe non-overlapping work.

