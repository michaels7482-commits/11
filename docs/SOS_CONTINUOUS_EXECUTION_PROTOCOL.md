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

