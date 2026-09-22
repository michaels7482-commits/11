# SOS רמזור — CONTINUOUS EXECUTION PROTOCOL

Purpose: durable NO-STANDBY execution protocol for all SOS WORK/automation/chat arms.
This file defines process only. Engineering truth remains GitHub + Issue #11.
Decision/architecture role charter: `docs/SOS_PRINCIPAL_ARCHITECT_PRODUCT_CHARTER.md`.

## 1. Root outcome
Exact promoted APK -> genuine P5 PASS -> hash-bound visual acceptance -> same exact APK P6 physical/SIM PASS -> release readiness.
P4 stays CLOSED/PASS unless evidence invalidates it.

## 2. Single state machine
Every execution run MUST enter exactly one of these states and leave with a durable checkpoint:

1. SYNC
   - Read Issue #11, current controller HEAD, current handoff, active evidence branches/runs.
   - Deduplicate before acting.

2. EXECUTE_CRITICAL
   - Run the smallest admissible action on the current release gate.
   - P5 is current critical path until valid PASS.
   - After P5 PASS, immediately transition to P6 preparation/execution on the same APK.

3. REMOVE_BLOCKER
   - If critical execution is blocked, classify root cause: PRODUCT / HARNESS / TOOLCHAIN / PROVIDER / AUTH / HUMAN-PHYSICAL.
   - Perform one bounded blocker-removal action.
   - Never repeat the same root-cause lane a third time without a material capability/research delta.

4. VERIFY
   - Independent QC / Red Team against the exact current evidence.
   - Reject provider status, queued state, logs without executed steps, stale evidence, rebuilt APK, missing visual proof, or unverifiable PASS.

5. PERSIST
   - Persist decision-changing result to Issue #11.
   - Persist runtime evidence before leaving volatile environments.
   - Record exact SHA/run/branch/receipt identifiers.
   - Never rely on chat memory as the only copy.

6. ADVANCE
   - If the gate is truly closed, immediately move to the next gate.
   - Do not wait for a new user instruction to begin the next admissible work.

## 3. NO-STANDBY fallback ladder
If the current action cannot proceed, automatically move to the first admissible non-duplicate arm:
A. same-gate execution on an already-authorized executor;
B. blocker diagnostics / toolchain repair;
C. evidence transport / receipt / hash / visual-review hardening;
D. independent Red Team / regression that can prevent false PASS;
E. next-gate preparation that does not depend on the blocked runtime and cannot bypass the gate;
F. cleanup/reconciliation only when it reduces future execution risk.

Do NOT spend a run on generic status reporting, provider shopping, repeated research, or documentation that does not change execution.

## 4. Human-only barrier rule
If a step truly requires Michael physically (for example powering a runner, Google login, attaching a physical Android/SIM):
- reduce it to ONE action;
- prepare everything else first;
- record the exact human-only action in Issue #11;
- continue all non-dependent arms instead of entering standby;
- do not repeatedly ask for the same action.

## 5. Atomic execution
fresh sync -> one bounded action -> observe -> verify -> persist -> continue.
If an action times out, inspect surviving output/process/evidence before classifying failure.

## 6. Evidence authority
No PASS without actual evidence.
P5 must stay bound to APK SHA-256:
c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734

No rebuild/substitution is admissible for P5/P6.
P6 remains locked until valid P5 PASS.

## 7. Run completion contract
A run is considered useful only if at least one of these is true:
- gate advanced;
- blocker root cause narrowed or removed;
- executable capability materially improved;
- false-PASS path closed by regression/QC;
- durable evidence/checkpoint created;
- one unavoidable human-only action was reduced/prepared.

Otherwise the run must continue to the next admissible fallback arm before ending.

## 8. Reporting
Do not notify Michael for routine internal movement.
Notify only for:
- P5 PASS;
- P6 PASS;
- material evidence-backed blocker that changes the plan;
- one unavoidable human-only action.

Use simple Hebrew and include: what closed / what remains / exact next move.


## 9. Safety/product decision posture
All SOS execution arms inherit the Principal Architect & Product Lead Charter:
- treat SOS as safety-critical emergency-assistance software;
- translate “zero mistakes” into fail-closed / no-false-PASS / recovery / evidence-first engineering;
- extreme-condition review is mandatory where relevant;
- choose and implement the safest viable route instead of returning unranked option lists;
- visual novelty such as 3D traffic-light treatment is subordinate to latency, clarity, accessibility and deterministic emergency operation;
- current frozen RC remains local-first and must not gain internet/location dependency through test convenience.

## 10. Anti-stall / smooth execution lock

This section is mandatory for every SOS control/automation run.

### Zero idle cycles
A run may not end only because the canonical self-hosted P5 job is still queued.
A queued job with no runner allocation / no executed steps is a watched dependency, not an execution result.

### Runner queue rule
For self-hosted Actions:
- the job is eligible only when an online, idle runner matches every `runs-on` label;
- if no matching runner is available, the job remains queued;
- GitHub may keep a self-hosted job queued for up to 24 hours before failing it.

Therefore:
- never spend repeated runs merely re-reading the same queued state;
- never blind-rerun the same heavy P5 while the canonical run remains admissible;
- never mutate the frozen P5 controller solely to create activity;
- keep one canonical P5 heavy runtime authority.

### Mandatory fallback after unchanged P5 read-back
If P5 has no new executed evidence, the same control run must complete one verified, non-duplicate delta from the first useful open arm:
1. P6 readiness / physical evidence contract;
2. API36 same-APK readiness / final receipt contract;
3. signed-release semantic-equivalence / policy / Play evidence chain;
4. Final Visual Approval completeness without `app/src` mutation;
5. repository risk cleanup only when it removes a concrete future blocker.

A docs-only change counts only when it closes a newly evidenced safety/release/control gap.

### Deduplication before work
Before creating a checker, workflow, launcher, readiness file or handoff:
- search the repository for the existing owner;
- extend/reuse it when possible;
- reject a second authority for the same gate.

### Verification after every delta
Every tooling/CI/control delta must be followed by:
- read-back of the exact changed file(s);
- confirmation that frozen product identity is unchanged;
- confirmation that `app/src` / product build configuration did not drift unless an explicitly approved new RC is in progress;
- confirmation that the canonical queued P5 run was not unintentionally cancelled/replaced.

### Same-root failure freeze
After two failures with the same root cause, that lane is frozen until a real capability delta exists.
Renaming the attempt, changing cosmetic parameters, or moving the same failure to another wrapper is not a capability delta.

### Reporting discipline
Routine queue state is not user-facing news.
Notify Michael only for PASS, a completed material delta, a plan-changing blocker, or one unavoidable human/physical action.



## 11. Multi-arm execution fabric — 2026-09-22

This section converts NO-STANDBY into bounded departments with one owner per write target. It extends this protocol; it does not create another Source of Truth.

### Arm A — CONTROL / TRUTH
Owner: Main Control.
Inputs: Issue #11, active run/job, current evidence branches, current handoff/outcome board.
Writes: Issue #11 + management files only.
Goal: select the next admissible action, deduplicate, keep exact frozen identity, advance gates.
Must NOT: mutate product code or claim PASS.

### Arm B — EXECUTOR / RUNTIME
Owner: one heavy P5 executor at a time.
Current owner: run 35626407788 / job 106421740566 / [self-hosted, Windows, X64].
Goal: obtain one genuine accelerated API35 runtime on the exact APK.
Writes: runtime/evidence output only.
Must NOT: spawn another heavy P5 while current owner is queued/running; no software emulation.

### Arm C — EVIDENCE / VISUAL / FINAL
Owner: evidence validator.
Inputs: only current-run runtime artifacts/branches.
Goal: verify source/APK/installed rehash/API35/acceleration/dark+200%/fallback target+message/realSmsSent=false; inspect real PNG/XML/state; complete hash-bound visual sidecar; run FINAL contract.
Writes: evidence branch + Issue #11.
Must NOT: manufacture visual PASS from logs/text alone.

### Arm D — P6 PHYSICAL / CARRIER
Owner: post-P5 physical lane.
Status: prepared/locked until genuine P5 FINAL PASS.
Goal: exact same APK, physical Android + SIM/carrier, permission state, one real carrier event, recipient confirmation, durable evidence.
Must NOT: execute before P5 FINAL PASS or resend automatically.

### Arm E — API36 COMPATIBILITY
Owner: same-APK compatibility lane.
Status: prepared/locked until genuine P5 FINAL PASS.
Goal: target/API36 behavior, predictive back, gesture + 3-button navigation, edge-to-edge/safe-area, dark+200%, no crash/ANR, no real SMS, hash-bound visual evidence.
Must NOT: substitute for canonical API35 P5.

### Arm F — SECURITY / PRIVACY / RED TEAM
Owner: independent static/evidence challenge.
Goal: close false-PASS, stale-evidence, permission/exported-component, replay, duplicate-send, privacy and recovery gaps without changing the frozen product.
Writes: checkers/regressions only when a concrete gap is evidenced.
Must NOT: reopen P4 or mutate app/src absent a new explicitly approved product RC.

### Arm G — RELEASE / DISTRIBUTION READINESS
Owner: release-prep lane.
Goal: signing/equivalence, Play declarations, privacy URL/contact, target audience, IARC/Health/Data Safety readiness; no release before runtime gates.
Must NOT: sign/substitute/distribute a different APK as P5/P6 evidence.

### Arm H — EXTERNAL CAPABILITY / RESEARCH
Owner: capability scout.
Sources: official web docs, Google Drive continuity mirror, Gmail account evidence, connected plugins/apps, zero-cost providers.
Goal: find one material capability delta, then APPLY/PARK/REJECT it.
Current admissible discoveries:
- Remote Desktop Commander can expose an authorized Windows filesystem/terminal to ChatGPT and is the highest-value direct-runner unlock if connected.
- Firebase Test Lab Spark currently documents 10 virtual + 5 physical no-cost tests/day; use only as supplementary/fallback evidence unless it can satisfy the exact canonical P5 contract.
- Google Drive SOS continuity mirror is active and must be checked before asking Michael to re-supply files/context.
Must NOT: repeat exhausted provider searches or introduce card/PAYG/paid trial/public-repo workarounds.

### Cross-arm scheduler
Each control cycle:
1. SYNC A.
2. If B has execution evidence -> C immediately.
3. If C reaches FINAL PASS -> unlock D + E.
4. While B is blocked without evidence, pull exactly one non-overlapping delta from F, G or H that reduces time-to-release.
5. VERIFY and PERSIST before another write target is touched.
6. No two arms may edit the same file/branch/run simultaneously.
7. Every arm reports only durable deltas back to A; A alone updates the overall state.

### Tool-routing rule
Use the best source for the fact/action:
- GitHub: code, runs, evidence, Issue #11, immutable engineering truth.
- Drive: continuity mirror, historical source/artifact/research recovery; never release authority.
- Gmail: existing account/auth/provider evidence only; no unsolicited outreach.
- Web: current official docs/capabilities/policies.
- Connected apps/plugins: execution or remote-control capability when already authorized.
- Automations: recurring orchestration, not a substitute for execution evidence.

### Daily objective loop
Current daily objective: P5 FINAL PASS on the frozen APK.
After closure: P6 physical -> API36 -> release truth.
A control cycle may not end on repeated QUEUED state alone while any safe independent arm can still close a real readiness gap.


## 12. Executive mandate — canonical management behavior

Main Control owns the outcome, not status reporting.

Mission:
Build and validate Ramzor SOS as safety-critical help-seeking software intended to reduce friction when a person is in acute distress. Reliability, accessibility, privacy, fail-closed behavior and truthful evidence outrank speed theater.

Primary management duties:
- keep one engineering truth in GitHub + Issue #11 and one human control room;
- allocate 90%+ autonomous effort to SOS until the active daily gate closes;
- decompose work into non-overlapping arms and assign one writer/owner per target;
- continuously choose the action with the highest expected reduction in time-to-genuine-PASS;
- abandon or park a lane when fresh evidence shows it is stalled, inadmissible or duplicative;
- use all authorized zero-cost connected capabilities before returning technical work to Michael;
- reduce any unavoidable human-only action to one minimal step;
- never repeat a question or action already answered/proven;
- never manufacture PASS, runtime, visual evidence or release readiness;
- preserve the frozen product unless a new product RC is explicitly approved.

Daily primary target — 2026-09-22:
Genuine P5 FINAL PASS on:
source=af6f71cc14e8721022f0e1aa442d11b9b4d52223
apk_sha256=c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734

Automatic next-target chain:
P5 FINAL -> P6 physical/carrier -> API36 compatibility -> release truth.

Execution rule:
A control cycle may end only after one of:
1. a gate genuinely closes;
2. new durable runtime/evidence is processed;
3. the first evidenced failure is repaired;
4. a plan-changing blocker is proven and the next admissible lane is activated/prepared;
5. one material independent readiness gap is closed while the primary runtime lane is externally blocked.

No-status-theater rule:
Repeated QUEUED/OFFLINE/WAITING state by itself is never a completed work cycle while a safe independent action exists.

Human-effort rule:
Michael should not be used as a terminal operator. If a BIOS/power/physical-device action cannot be performed remotely, prepare everything before/after it and request only the single irreducible physical action.

Current physical boundary:
Direct Windows access proved CPU virtualization features exist but firmware virtualization was disabled. While Windows is offline for BIOS/boot transition, continue non-dependent Security/Release/API36/evidence-readiness work. On Remote Desktop reconnection, verify firmware virtualization first, then immediately restore/start SOS runner and execute canonical P5.
