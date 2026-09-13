# SOS — NO-STANDBY provider decisions

Updated: 2026-09-13

Purpose: prevent each automation run from re-testing the same blocked builders. This file is operational evidence for provider transition; it does not replace `docs/FREE_ANDROID_BUILD_FAILOVER.md` or the canonical build contract.

## Hard rule
A run may not end only with “builder blocked / still blocked / no artifact”. If the active builder cannot execute the frozen approved SHA, the same run must either transition to the next eligible provider or perform concrete work that materially advances APK/Release readiness.

Every external provider must satisfy all of these:
- private repository remains private;
- no credit card, paid trial, pay-as-you-go, automatic billing or paid credits;
- exact approved source SHA/ref is checked out;
- `bash ci/assert_provider_checkout.sh` passes;
- Android candidate build delegates only to `bash ci/android_candidate_build.sh`;
- APK/AAB/hash/source evidence belongs to the same SHA;
- candidate AAB is explicitly unsigned structural test evidence and not a Play upload candidate.

## Active priority

### 1. GitHub Codespaces — FIRST
Status: READY FOR AUTHORIZED USER CREATION / BUILD CONTRACT PREPARED.

Why first:
- separate included quota from GitHub Actions;
- private repository supported;
- no payment method required to consume included quota; without billing, exhausted quota blocks rather than auto-charging;
- repository already contains `.devcontainer/devcontainer.json` and `.devcontainer/sos_build.sh`;
- build wrapper calls canonical build only and may publish evidence only to `artifacts/sos-codespaces`.

Blocker boundary: current ChatGPT GitHub connector does not expose Codespace creation, so creation may require one account-authorized UI action. That does not stop NO-STANDBY work on other routes.

### 2. CircleCI Free — ACTIVE FALLBACK
Status: CONFIG READY; CONNECTION REQUIRES ONE-TIME GITHUB APP AUTHORIZATION.

Official current facts verified 2026-09-13:
- Free plan $0 and no credit card required;
- up to 30,000 credits / roughly up to 6,000 small-Docker build minutes;
- private/personal builds supported;
- when free credits reach zero, personal builds are blocked until refill rather than billed separately on Free;
- connecting GitHub Cloud requires installing/authorizing CircleCI's GitHub App and selecting the repository.

Repo config: `.circleci/config.yml` accepts canonical candidate and `build/sos-rc-*`, verifies provider checkout, then calls canonical build.

### 3. Codemagic Individual Free — ACTIVE FALLBACK
Status: CONFIG READY; CONNECTION REQUIRES ONE-TIME GITHUB APP AUTHORIZATION.

Official current facts verified 2026-09-13:
- personal/individual account receives 500 free macOS M2 build minutes each month;
- additional billing is a separate opt-in path and must remain disabled;
- private GitHub repositories require Codemagic CI/CD GitHub App authorization;
- personal account is usable without requiring a Team.

Repo config: `codemagic.yaml` accepts canonical candidate and `build/sos-rc-*`, verifies provider checkout, then calls canonical build.

### 4. Buildkite Free — ACTIVE FALLBACK
Status: CONFIG READY; CONNECTION/ORG SETUP REQUIRES GITHUB APP AUTHORIZATION.

Official current facts verified 2026-09-13:
- Free plan $0;
- no credit card required to start;
- up to 2,000 Linux vCPU minutes/month on Free;
- Buildkite hosted agents support private GitHub repositories after full-access GitHub App authorization;
- GitHub App code access can be restricted to the selected repository and hosted agents receive short-lived repository-scoped credentials.

Repo config: `.buildkite/pipeline.yml` accepts canonical candidate and `build/sos-rc-*`, passes provider SHA/ref into the pinned Android SDK container, then calls canonical build.

### 5. Appcircle Starter — ACTIVE RESEARCHED FALLBACK
Status: ELIGIBLE; REPOSITORY PROFILE CONNECTION NOT YET AUTHORIZED.

Official current facts verified 2026-09-13:
- Starter is “Always Free”;
- 1 concurrent build;
- 30-minute maximum build time;
- 20 builds per month;
- Android Java/Kotlin build profiles supported;
- private GitHub repositories can be connected via GitHub App, with owner/admin access required;
- any commit/branch can be selected for build.

Do not create a competing Android source tree inside Appcircle. The build profile must checkout the frozen approved GitHub SHA and invoke the repository-owned build contract or an equivalent thin wrapper.

### 6. Semaphore — CONDITIONAL FALLBACK
Status: HOLD-ACTIVE / VERIFY CLOUD PLAN BEFORE AUTHORIZATION.

Evidence:
- current docs support GitHub login/app/OAuth and private repository access;
- official onboarding states no credit card required for the trial;
- current free-cloud entitlement/overage behavior was not established as clearly as CircleCI/Appcircle/Codemagic/Buildkite from fresh primary pricing material.

Use only if a fresh signup screen confirms no payment method and no automatic post-trial billing path. Repo config `.semaphore/semaphore.yml` is already a thin wrapper around the canonical build.

## Rejected or held providers

### GitLab direct CI for private GitHub repo — REJECT ACTIVE FREE PATH
Fresh GitLab documentation states the “CI/CD with a GitHub repository” external-repository integration is Premium/Ultimate. Do not route a Free-only build through this feature. `.gitlab-ci.yml` may remain as a dormant mirror/manual-import template, but GitLab is not in the active no-cost provider chain unless a genuinely free private mirror route is separately proven.

### Buddy — HOLD
Fresh Buddy marketing/pricing pages advertise a Free plan and no-card trial, but current Terms language also states a credit card or PayPal account is needed to continue after trial. Because that conflicts with the SOS no-payment rule, Buddy stays HOLD until the contradiction is resolved from authoritative account behavior/terms.

### Floot native project — HOLD
The connected Floot project is a different source/package, not an exact checkout of the canonical SOS Android repo. Do not consume its native build allowance for a non-canonical APK.

### Floot VM — HOLD
No persistent workspace / Docker / Java / Git suitable for the canonical Android build path.

### Hugging Face Jobs — REJECT
Pay-as-you-go / positive credit balance requirement conflicts with NO-CARD / NO-PAID.

### Replit — REJECT WHILE SUBSCRIPTION REQUIRED
Re-evaluate only if account/product state changes without payment.

### GitHub-hosted Actions — INFRASTRUCTURE/QUOTA
`runner_id=0/null`, zero steps/no logs remains infrastructure/quota evidence, not code failure. No blind retries.

## Provider transition rule
At each NO-STANDBY run:
1. Check `artifacts/sos-codespaces` first for verified artifact evidence.
2. Try the highest-priority already-authorized eligible provider.
3. If authorization is absent and cannot be created by the available connector, mark that provider `AUTH_REQUIRED`, move immediately to the next provider, and continue concrete work.
4. Never substitute a different app/source tree merely because its builder is available.
5. Never end with a provider-status-only report.
