# SOS — NO-STANDBY provider decisions

Updated: 2026-09-14

Purpose: prevent each automation run from re-testing the same blocked builders. This file is operational evidence for provider transition; it does not replace `docs/FREE_ANDROID_BUILD_FAILOVER.md`, `docs/EXECUTION_PRIORITY.md` or the canonical build contract.

## Hard rule
A run may not end only with “builder blocked / still blocked / no artifact”. If the active builder cannot execute the frozen approved SHA, the same run must either transition to the next eligible provider or perform concrete work that materially advances APK/Release readiness.

NO-CLICK-BACK: owner-only UI is not a stopping condition. Do not return a click/login/tool-selection request to Michael as the default outcome. Continue through autonomous connected/free routes and P1–P4 work first. Ask for one owner action only if every viable autonomous route in that run is exhausted and the action is truly indispensable.

Every external provider must satisfy all of these:
- private repository remains private;
- no credit card, paid trial, pay-as-you-go, automatic billing or paid credits;
- exact approved source SHA/ref is checked out;
- `bash ci/assert_provider_checkout.sh` passes;
- Android candidate build delegates only to `bash ci/android_candidate_build.sh`;
- `SOS_VERIFY_REPRODUCIBLE=1` in the provider run;
- APK/AAB/hash/source/build-log evidence belongs to the same SHA;
- candidate AAB is explicitly unsigned structural test evidence and not a Play upload candidate.

### Research / provider value gate
A provider, source or tool is not useful merely because it is free. Before opening a new provider/research arm, require a concrete unresolved decision/evidence gap and a plausible path to change the next action, close P4 evidence, expose an executed root cause, prevent a false PASS, or materially improve exact-SHA provenance/reproducibility/artifact retrieval. If an adapter/config/decision already exists and its dependencies have not changed, REUSE/DUPLICATE rather than rebuilding it. Every provider investigation ends in APPLY, VERIFY/BENCHMARK, REJECT, DEFER with a re-entry trigger, or DUPLICATE/REUSE.

## Active execution order
`docs/EXECUTION_PRIORITY.md` is authoritative for order. The current live order is:
1. `SOS_FINISH_NOW.cmd` — primary finish path: best-effort self-hosted runner start, then direct Local Windows P4 regardless of Actions queue state.
2. `SOS_BUILD_LOCAL_WINDOWS.cmd` / `tools/local_p4_windows.ps1` — direct local P4 fallback on the exact frozen RC.
3. GitHub self-hosted Windows controller — parallel retrievable-artifact route when a runner is actually online; never a blocker for 1/2.
4. GitHub Codespaces.
5. CircleCI.
6. Buildkite.
7. Codemagic.
8. Appcircle.
9. Another private/no-card/non-PAYG worker only after APPLY-level verification.

This order supersedes older provider-first ordering. A docs/CI-only reordering does not move the frozen RC.

Semaphore is currently DEFER under the absolute NO-PAYG rule; Buddy remains DEFER unless its canonical provider gate changes.

## Provider decisions

### Local Windows direct P4 — APPLY / PRIMARY
Status: PRIMARY FINISH PATH PREPARED.

- launcher: `SOS_FINISH_NOW.cmd`;
- direct fallback: `SOS_BUILD_LOCAL_WINDOWS.cmd` → `tools/local_p4_windows.ps1`;
- fresh-resolves source truth before build;
- checks the remote frozen RC and builds it in a detached exact-SHA worktree;
- delegates only to `ci/android_candidate_build.sh`;
- requires `SOS_VERIFY_REPRODUCIBLE=1` and `SOS_REQUIRE_FROZEN_RC=1`;
- candidate signing inputs are forbidden;
- PASS evidence is written under `%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT\<SHA>`;
- self-hosted Actions availability is best-effort only and must not block direct local P4.

Do not create another local controller. Do not rebuild the moving candidate for P4.

### GitHub self-hosted Windows — APPLY WHEN RUNNER ONLINE
Status: CONTROLLER PREPARED; infrastructure state must be distinguished from code execution.

- `runner_id=0/null`, `steps=[]/null`, or no logs means runner unavailable/unallocated, not code failure;
- no blind rerun while the runner remains offline;
- when online, controller fresh-resolves source truth, builds the full-SHA RC and uploads immutable PASS evidence;
- the self-hosted route is useful for retrievable GitHub artifacts, but it is not a prerequisite for direct local P4.

### GitHub Codespaces — APPLY / CLOUD FIRST
Status: BUILD CONTRACT PREPARED; current ChatGPT GitHub connector cannot create a Codespace itself.

Fresh official GitHub evidence verified 2026-09-14:
- this repository is owned by a personal GitHub `User` account and is private;
- personal accounts include a monthly Codespaces free quota; GitHub Free personal accounts include 120 core-hours + 15 GB-month storage, and Pro personal accounts include 180 core-hours + 20 GB-month storage;
- when no valid payment method is configured, usage beyond included quota is blocked rather than silently continuing into billable usage;
- this satisfies the SOS no-card boundary as long as no payment method/spending path is enabled for the Codespace.

Repo contract:
- private repository supported;
- repo already contains immutable `.devcontainer` toolchain and one-run reproducible builder;
- build delegates only to canonical `ci/android_candidate_build.sh`;
- publication is only to immutable `artifacts/sos-codespaces-<FULL_SOURCE_SHA>`;
- no force-push; `BUILD_LOG.txt` is mandatory.

If creation is owner-only in the current surface, do not stop the run there: continue to the next eligible path or concrete P1–P4 work.

### CircleCI Free — APPLY WHEN CONNECTED
Status: CONFIG READY; private GitHub authorization is external if not already connected.

Fresh official CircleCI evidence verified 2026-09-14:
- Free plan is $0 and explicitly requires no credit card;
- personal/private builds receive 30,000 credits monthly, advertised as up to roughly 6,000 small-Docker build minutes;
- when free credits reach zero, personal builds are blocked until refill rather than billed separately under the Free plan;
- private repositories are supported by the Free plan.

Repo config `.circleci/config.yml` is frozen-RC-only, verifies exact checkout, requests reproducibility and calls the canonical build only. Do not create a second CircleCI config.

### Buildkite Free — APPLY WHEN CONNECTED
Status: CONFIG READY; private GitHub authorization is external if not already connected.

Fresh official Buildkite evidence verified 2026-09-14:
- Free plan is $0, up to 5 users and up to 10 concurrent jobs;
- up to 2,000 Linux vCPU-minutes/month on the Free plan;
- free-plan build retention is 30 days, artifact retention is 30 days, with 50 GB/month artifact storage and 250 GB/month artifact downloads;
- start/trial flow explicitly says no credit card required;
- hosted Linux agents can access a private GitHub repository when the full-access Buildkite GitHub App is authorized for that repository; code access is included for hosted agents.

Repo config `.buildkite/pipeline.yml` uses the pinned Android image, exact provider checkout, reproducibility mode and the canonical build entrypoint. Do not create a second Buildkite adapter. Any account connection remains owner/external authorization; do not stop the loop merely to request it while local/autonomous routes still exist.

### Codemagic Individual Free — APPLY WHEN CONNECTED
Status: CONFIG READY; private GitHub authorization is external if not already connected.

Fresh official Codemagic evidence verified 2026-09-14:
- individual personal accounts receive 500 free macOS M2 minutes per month, reset monthly;
- additional usage is only charged when billing is explicitly enabled on the personal account;
- Team accounts do not receive those 500 individual free minutes;
- the existing repo config deliberately targets `mac_mini_m2`, matching the free individual compute class.

Repo config `codemagic.yaml` requests one-run reproducibility and canonical build. If exact SDK 36 / Build Tools 36.0.0 are unavailable, fail closed. Do not create a second Codemagic workflow.

### Appcircle Starter — CONDITIONAL APPLY
Status: thin adapter exists; private repository profile must already be authorized before it can be autonomous.

Fresh official Appcircle evidence verified 2026-09-14:
- Starter is marked “Always Free”;
- 1 concurrent build, 30-minute maximum build duration, 20 builds/month;
- GitHub repositories can be connected using the Appcircle GitHub App and access can be scoped to selected repositories;
- private repositories are supported through GitHub authorization or SSH;
- Appcircle can build a selected commit from the connected repository.

The 30-minute ceiling is a real acceptance constraint. Use this provider only if the canonical reproducible build can reasonably fit or fail fast within the limit. Do not create a competing Android source tree. Only exact frozen GitHub source plus the repo-owned canonical build contract is acceptable.

### Semaphore — DEFER UNDER CURRENT NO-PAYG RULE
Status: CONFIG TEMPLATE READY; not an active execution path under current SOS policy.

Fresh official pricing evidence shows a monthly free-credit allowance but cloud usage is structured as pay-as-you-go beyond that allowance. Signup may be possible without a card, but the SOS policy also forbids PAYG / paid-credit dependence. Therefore do not spend build attempts, connection effort or repeated research cycles here under the current terms. Re-evaluate only if official pricing/account behavior changes to a strictly free path with a hard billing block and no card/PAYG requirement. Keep `.semaphore/semaphore.yml` only as a dormant, policy-compliant template; its existence is not authorization to execute.

### GitLab direct CI for private GitHub repo — REJECT ACTIVE FREE PATH
Fresh official GitLab documentation verified 2026-09-13 states `CI/CD for external repositories` and the GitHub external-repository integration are Premium/Ultimate. Free `Repository by URL` import exists, but private import requires source credentials and does not provide the approved autonomous exact-SHA GitHub external-CI path. `.gitlab-ci.yml` remains a dormant template only.

### Buddy — DEFER
Free/trial messaging and billing continuation terms are not clean enough for the no-card rule, and the immutable-image provider gate must also pass. Do not use until both are resolved.

### Floot native — REJECT CANONICAL BUILDER
Live connected-account evidence on 2026-09-13: project `SOS Build Worker` is on Free and shows 2 native builds remaining. However Floot native publishing wraps Floot web source with Capacitor; it does not build the canonical Android/Gradle repository. The project has no GitHub resource connected. Do not spend native builds on a non-canonical APK.

### Floot VM — REJECT CANONICAL BUILDER
Live probe shows `run_code_in_vm` executes in a new isolated temp filesystem on each call; a marker written under HOME disappeared on the next call. No GitHub credential/resource is connected to the project. This cannot currently provide persistent exact-SHA private-repo Android build state without creating a competing transfer/source path.

### Replit — REJECT THROUGH CURRENT CONNECTOR
Current connected Replit surface can create/update Replit apps but does not expose a generic exact-SHA private Gradle-repo import/build worker. Do not rewrite SOS into a Replit-native source tree merely to obtain an artifact.

### Hugging Face Jobs — REJECT
Pay-as-you-go / positive-credit behavior conflicts with NO-CARD / NO-PAID.

### Vercel through current connector — REJECT ANDROID BUILDER
Current connector does not expose a generic Android worker capable of the canonical Gradle/toolchain contract.

### GitHub-hosted Actions — INFRASTRUCTURE BOUNDARY
Hosted quota remains exhausted. A hosted run that ends before runner allocation with `runner_id=0`, `steps=[]`, or no logs is infrastructure/quota evidence, not code failure. No blind retries.

## Provider transition rule
At each NO-STANDBY run:
1. Read live `docs/SOS_RELEASE_TRUTH_HE.md` and `docs/EXECUTION_PRIORITY.md`; derive the exact frozen RC/SHA and live execution order.
2. Check immutable exact artifact branches and workflow/provider artifacts for the same source SHA before opening research.
3. Apply the research/provider value gate before opening any new arm.
4. Prefer `SOS_FINISH_NOW.cmd` / direct Local Windows P4 whenever executable; self-hosted GitHub is parallel evidence transport, not a prerequisite.
5. For cloud failover, try the highest-priority already-authorized eligible provider.
6. If authorization is absent and cannot be created by the available connector, mark `AUTH_REQUIRED` internally and move immediately to the next provider; do not stop to ask Michael while another autonomous path exists.
7. Never substitute a different app/source tree merely because its builder is available.
8. If no builder can execute, continue concrete P1–P4 red-team, provenance, verifier, release-risk or provider-contract work.
9. Never end with a provider-status-only report.
