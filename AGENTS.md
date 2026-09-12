# SOS — Agent Engineering Protocol

This file applies to the entire repository.

## Evidence before claims
- Do not declare the app, APK, build, emulator smoke or release healthy/broken without fresh evidence from a path that actually executed.
- Keep these failure classes separate: **CODE FAILURE**, **BUILD/TOOLCHAIN FAILURE**, **GITHUB INFRASTRUCTURE/QUOTA FAILURE**.
- A hosted CI failure before runner allocation is not evidence of a code defect.

## CI RECOVERY / QUOTA FAILOVER — LOCKED
As of 2026-09-12 the GitHub account has reached 100% of the included 2,000 GitHub Actions minutes and the additional-spend budget is $0.

1. Stop unnecessary GitHub-hosted retries while the quota/infrastructure condition persists.
2. For `runner_id=0`, zero steps, no allocated runner, or no usable logs, investigate GitHub quota/infrastructure first.
3. Keep PR #4 and its current HEAD as the active SOS work candidate unless a real engineering reason requires a new head.
4. Continue all work that does not depend on GitHub-hosted runners: code review, local/static checks, Gradle/build-toolchain diagnosis, release-readiness review, documentation and any executable local verification.
5. Prefer free local/self-hosted build/test/emulator verification when the available environment permits it. Keep the repository private. Do not make it public to obtain Actions minutes.
6. Do not purchase Actions minutes, runners, credits or paid CI without Michael's explicit approval.
7. Do not change code merely to make an infrastructure/quota failure disappear.
8. If Michael must perform an unavoidable manual step, give exactly one clear action at a time, with the exact place to click and expected result.
9. When GitHub-hosted Actions becomes available again, run fresh verification on the same relevant HEAD before restoring hosted CI as the primary path: Android APK build, Product Release QA Gates and Android Emulator Smoke.
10. Do not merge or declare Release until the required gates have genuine fresh evidence on the same relevant HEAD.

**Permanent failover rule:** `0 steps / no runner / no logs` ⇒ quota/infrastructure first ⇒ free/local failover ⇒ continue work. A provider blocker is not a project blocker.

## Safety boundary
The final SOS product still requires real-device Android testing with SIM/carrier behavior before public release. CI or emulator evidence never substitutes for that physical acceptance boundary.
