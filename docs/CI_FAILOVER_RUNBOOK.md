# SOS — Zero-Cost CI Failover Runbook

Updated: 2026-09-12

## Purpose
Keep the SOS project moving while GitHub-hosted Actions is blocked by the exhausted included-minute quota. This runbook preserves PR #4 and its current engineering head while adding a free local/self-hosted verification route.

## Current source boundary
- Repository: `michaels7482-commits/11` (PRIVATE)
- Release-readiness PR: #4
- PR #4 source head at failover branch creation: `759deb9b5c274284e6cdb5b2ced5712cec942289`
- Failover branch: `ci/sos-local-free-failover`
- Do not merge PR #4 or claim release readiness until Build + QA + Emulator evidence are fresh on the same relevant source and the real-device/SIM boundary is separately respected.

## Failure taxonomy
Classify failures as one of:
1. `CODE`
2. `BUILD_TOOLCHAIN`
3. `GITHUB_INFRA_QUOTA`
4. `PHYSICAL_DEVICE_SIM_REQUIRED`

`runner_id=0`, zero executed steps, no runner allocation or no usable logs => investigate `GITHUB_INFRA_QUOTA` first. Do not patch product code without evidence that product code caused the failure.

## Canonical zero-cost path

### 1. Install/verify the local toolchain
Run on a trusted Windows x64 computer:

`SETUP_ZERO_COST_CI.cmd`

The setup prepares, where missing:
- Git for Windows + Git Bash
- Node.js
- Python 3
- Java 17 JDK
- pinned Gradle 8.13
- Android SDK platform 36/build-tools 36.0.0/platform-tools
- Android Emulator + API 35 Google APIs x86_64 image
- repository-level GitHub self-hosted runner label `sos-ci`

No paid CI service is installed.

### 2. Local verification order
Run `RUN_LOCAL_CI.cmd` or the PowerShell orchestrator directly:

1. `build` — organization content + debug APK + API 36/Java-only 16KB boundary
2. `qa` — build + 77-point release gate + privacy/permission gates + Play SEND_SMS readiness + PWA privacy smoke + Android lint
3. `emulator` — build + the exact canonical emulator-smoke script extracted from `.github/workflows/emulator-smoke.yml`
4. `all` — complete local engineering verification

Each run writes local JSON evidence under `artifacts/local-ci/` and records explicitly that:
- GitHub-hosted minutes used = 0
- physical SIM PASS = false
- physical device PASS = false

### 3. Self-hosted automation
After local QA is green, register the dedicated repository runner and run:

`.github/workflows/verify-self-hosted.yml`

The workflow:
- requires labels `[self-hosted, Windows, X64, sos-ci]`
- runs the canonical local orchestrator
- stores APK/lint/evidence only on the trusted runner during quota recovery
- has no automatic `pull_request` execution
- never converts emulator evidence into real-device/SIM evidence

## Safety-critical emulator rule
There must be one canonical emulator scenario, not two drifting copies.

`tools/run_existing_emulator_smoke.ps1` extracts the exact `script: |` body from `.github/workflows/emulator-smoke.yml` and executes that script against the local API 35 emulator. If the workflow structure changes and extraction is no longer unambiguous, the local smoke must fail closed rather than silently run stale logic.

## Real-device boundary
Even a fully green local/self-hosted build + QA + emulator run does **not** prove:
- actual SMS send behavior on Michael's real carrier/SIM
- OEM permission behavior
- real-device accessibility behavior
- real emergency reliability
- public release readiness

A real Android device with a SIM remains required before public distribution of the direct-send path.

## Hosted workflow policy during quota recovery
Existing GitHub-hosted workflows are historical/manual fallback candidates. Before failover is merged into the active branch, automatic hosted triggers must be disabled or converted to manual-only so ordinary pushes do not consume/retry blocked hosted capacity.

Do not delete the signed production release workflow or expose signing secrets. `release-product.yml` remains manually invoked and secret-gated.

## Cost/privacy boundary
Allowed:
- private GitHub repository
- local Windows build/QA/emulator
- GitHub self-hosted runner on trusted existing hardware
- free/open-source tooling

Forbidden without Michael's exact approval:
- paid GitHub minutes
- budget increase above $0
- paid cloud runners/CI
- paid trial/credits
- making the repository public for free hosted Actions
- copying signing secrets into local scripts or chat

## Work order
1. Activate local toolchain
2. Local Build PASS/FAIL
3. Local QA PASS/FAIL
4. Local Emulator Smoke PASS/FAIL
5. Register/start `sos-ci` runner
6. Self-hosted verification on exact head
7. Reconcile PR #4 status without changing product logic unless evidence identifies a real defect
8. Merge only when engineering gates are green and mergeability/source freshness are resolved
9. Physical device + SIM validation before public release

## Reporting contract
Every meaningful update must contain:
- `DELTA:` what changed
- `EXECUTED ON:` local / self-hosted / hosted / physical device
- `EVIDENCE:` exact command/run/hash/check count
- `STATUS:` PASS / FAIL / BLOCKED / PREPARED
- `NEXT:` one concrete next action

If execution has not occurred, report `PREPARED`, never `PASS`.
