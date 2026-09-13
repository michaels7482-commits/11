# SOS — NO-STANDBY provider decisions

Updated: 2026-09-13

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
Use the order in `docs/EXECUTION_PRIORITY.md`, subject to the live value gate and current provider terms. Current verified order:
1. GitHub Codespaces
2. CircleCI
3. Buildkite
4. Codemagic
5. Appcircle
6. Another private/no-card/non-PAYG worker only after APPLY-level verification

Semaphore is currently DEFER under the absolute NO-PAYG rule; Buddy remains DEFER unless its canonical provider gate changes.

## Provider decisions

### GitHub Codespaces — APPLY / FIRST
Status: BUILD CONTRACT PREPARED; current connector cannot create a Codespace itself.

- separate quota from GitHub-hosted Actions;
- private repository supported;
- repo already contains immutable `.devcontainer` toolchain and one-run reproducible builder;
- build delegates only to canonical `ci/android_candidate_build.sh`;
- publication is only to immutable `artifacts/sos-codespaces-<FULL_SOURCE_SHA>`;
- no force-push; `BUILD_LOG.txt` is mandatory.

If creation is owner-only in the current surface, do not stop the run there: continue to the next provider or concrete P1–P4 work.

### CircleCI Free — APPLY WHEN CONNECTED
Status: CONFIG READY; private GitHub authorization is external if not already connected.

Repo config `.circleci/config.yml` accepts canonical candidate / frozen RC, verifies checkout, requests reproducibility and calls the canonical build only. Do not ask Michael to connect it until all already-connected autonomous routes have been exhausted.

### Buildkite Free — APPLY WHEN CONNECTED
Status: CONFIG READY; private GitHub authorization is external if not already connected.

Fresh official provider evidence verified 2026-09-13 confirms the Free plan does not require a credit card and hosted Linux agents include Docker tooling. This makes the existing repo config a real P4 candidate rather than a theoretical fallback. Repo config `.buildkite/pipeline.yml` uses the pinned Android image, exact provider checkout, reproducibility mode and the canonical build entrypoint. Do not create a second Buildkite adapter.

### Codemagic Individual Free — APPLY WHEN CONNECTED
Status: CONFIG READY; private GitHub authorization is external if not already connected.

Repo config `codemagic.yaml` requests one-run reproducibility and canonical build. The current personal free path is compatible with the configured M2 instance, subject to live account quota. If exact SDK 36 / Build Tools 36.0.0 are unavailable, fail closed. Do not create a second Codemagic workflow.

### Appcircle Starter — CONDITIONAL APPLY
Status: thin adapter exists; private repository profile must already be authorized before it can be autonomous.

Current Starter constraints include a bounded per-build duration, so treat this as a conditional execution path rather than spending repeated setup attempts. Do not create a competing Android source tree. Only exact frozen GitHub source plus the repo-owned canonical build contract is acceptable.

### Semaphore — DEFER UNDER CURRENT NO-PAYG RULE
Status: CONFIG TEMPLATE READY; not an active execution path under current SOS policy.

Fresh official pricing evidence verified 2026-09-13 shows a monthly free-credit allowance but cloud usage is structured as pay-as-you-go beyond that allowance. Signup may be possible without a card, but the SOS policy also forbids PAYG / paid-credit dependence. Therefore do not spend build attempts, connection effort or repeated research cycles here under the current terms. Re-evaluate only if official pricing/account behavior changes to a strictly free path with a hard billing block and no card/PAYG requirement. Keep `.semaphore/semaphore.yml` only as a dormant, policy-compliant template; its existence is not authorization to execute.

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

### GitHub-hosted / self-hosted Actions — INFRASTRUCTURE BOUNDARY
Hosted quota remains exhausted. A self-hosted run with `runner_id=0/null`, `steps=[]/null`, or no logs is infrastructure/runner-unavailable evidence, not code failure. No blind retries.

## Provider transition rule
At each NO-STANDBY run:
1. Read live `docs/SOS_RELEASE_TRUTH_HE.md` and derive the exact frozen RC/SHA.
2. Check only the immutable exact artifact branch `artifacts/sos-codespaces-<FULL_SOURCE_SHA>` for Codespaces evidence.
3. Apply the research/provider value gate before opening any new arm.
4. Try the highest-priority already-authorized eligible provider.
5. If authorization is absent and cannot be created by the available connector, mark `AUTH_REQUIRED` internally and move immediately to the next provider; do not stop to ask Michael.
6. Never substitute a different app/source tree merely because its builder is available.
7. If no builder can execute, continue concrete P1–P4 red-team, provenance, verifier, release-risk or provider-contract work.
8. Never end with a provider-status-only report.