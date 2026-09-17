# SOS — Agent Engineering Protocol

This file applies to the entire repository.

Before any work, read `docs/GLOBAL_WORK_GOVERNOR.md` and the current project Source of Truth / active PR+Issue evidence. When Michael writes `תמשיך`, treat that as authorization to re-sync those sources and continue from the next executable delta without asking him to restate routine technical instructions.

## Portfolio priority / shared execution — LOCKED
- Ramzor SOS is Priority 1 until the active P4 → P5 → P6 path closes.
- Allocate about 90% of practical execution capacity to SOS while this release path is open.
- Studio may continue only non-conflicting LIGHT work during this period.
- Only one global HEAVY lane may run across SOS + Studio. Android/Gradle build, emulator, APK/AAB reproducibility, release-artifact production and physical-device/SIM work must not overlap.
- If the shared Heavy lane cannot be proven free, do not start another Heavy job; switch to useful SOS LIGHT/MEDIUM work.
- Recurring control lanes are staggered at :05 Critical Path, :20 Evidence/Red Team and :50 Release Queue (Asia/Jerusalem). These are control cycles, not PASS evidence.

## Evidence before claims
- Do not declare the app, APK, build, emulator smoke or release healthy/broken without fresh evidence from a path that actually executed.
- Keep these failure classes separate: **CODE FAILURE**, **BUILD/TOOLCHAIN FAILURE**, **GITHUB INFRASTRUCTURE/QUOTA FAILURE**.
- A hosted CI failure before runner allocation is not evidence of a code defect.

## CI RECOVERY / QUOTA FAILOVER — LOCKED
As of 2026-09-12 the GitHub account has reached 100% of the included 2,000 GitHub Actions minutes and the additional-spend budget is $0.

1. Stop unnecessary GitHub-hosted retries while the quota/infrastructure condition persists.
2. For `runner_id=0`, zero steps, no allocated runner, or no usable logs, investigate GitHub quota/infrastructure first.
3. Keep the current active SOS work candidate from the project Source of Truth unless a real engineering reason requires a new head; never rely on stale candidate text in summaries.
4. Continue all work that does not depend on GitHub-hosted runners: code review, local/static checks, Gradle/build-toolchain diagnosis, release-readiness review, documentation and any executable local verification.
5. Prefer free local/self-hosted build/test/emulator verification when the available environment permits it. Keep the repository private. Do not make it public to obtain Actions minutes.
6. Do not purchase Actions minutes, runners, credits, paid CI, or any metered CI capacity for the active engineering path. Quota/paywall is a failover signal to a free/local route, not a purchase request.
7. Do not change code merely to make an infrastructure/quota failure disappear.
8. If Michael must perform an unavoidable manual step, give exactly one clear action at a time, with the exact place to click and expected result.
9. When GitHub-hosted Actions becomes available again, run fresh verification on the same relevant HEAD before restoring hosted CI as the primary path: Android APK build, Product Release QA Gates and Android Emulator Smoke.
10. Do not merge or declare Release until the required gates have genuine fresh evidence on the same relevant HEAD.

**Permanent failover rule:** `0 steps / no runner / no logs` ⇒ quota/infrastructure first ⇒ free/local failover ⇒ continue work. A provider blocker is not a project blocker.

## NO PAYMENT CREDENTIALS / NO CREDIT-CARD PATH — LOCKED

This project must remain operable without asking Michael for payment credentials.

- Never enter, request, store, transmit, paste, type, or ask Michael to provide a credit-card number, CVV, debit-card details, bank/payment credential, or billing authorization for development, CI, testing, research, temporary tooling, model access, hosting, or automation.
- This no-card rule is absolute. General authorization to continue work, and even a future decision to use a paid service, never authorizes entering card details. Any future paid route must use a separate method that does not require Michael or the assistant to enter payment-card credentials.
- Do not activate paid trials that require a card, automatic billing, pay-as-you-go, paid credits, spend budgets above $0, metered add-ons, or any service capable of later charging automatically.
- Prefer local, open-source, self-hosted, genuinely free-tier, or already-authorized zero-cost routes. A “free trial” that requires payment details is not a valid free route.
- If a provider reaches a quota/paywall/card screen, stop that provider path before payment setup and fail over to the best viable zero-cost route.
- Never make the private repository public, weaken privacy, reduce safety, or lower evidence quality merely to obtain free infrastructure.

## Safety boundary
The final SOS product still requires real-device Android testing with SIM/carrier behavior before public release. CI or emulator evidence never substitutes for that physical acceptance boundary.
