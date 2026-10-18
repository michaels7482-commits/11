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


## DANI-DIN V101 CENTRAL + POST-INSTALL UPGRADE — 2026-10-07 — NEWEST USER DIRECTIVE

This section is additive and applies whenever work touches `DANI_DIN_DELIVERY`, V101 deployment, runtime, MCP, agents, model routing, cross-device continuity or post-install upgrades.

1. Read root `DANI_DIN_V101_POST_INSTALL_SOVEREIGN_UPGRADE_HE.md` before changing or extending V101.
2. Canonical source release is V101 `101.0.7` from PR #32 / source commit `3dcf101610c8516eed556f0409baa98e45e2b39e`, package SHA-256 `320910be1d90caf8fbfa27ae11dc9df54ff9de2e4d62e65054824231441064db`.
3. 101.0.7 becomes central on a device only after exact device-side VERIFIED_PASS/readback. Preserve the prior DaniDin22/V101 state as rollback until both Laptop and Desktop independently pass.
4. After dual-device VERIFIED_PASS, immediately continue the post-install sovereign-upgrade directive. Preserve the ambitious autonomy vision; implement powerful capabilities behind leases, isolation, receipts, rollback and security tests instead of deleting them.
5. ZERO_SPEND remains locked. Never enable paid cloud inference, trials, credits or payment paths automatically.
6. Do not treat merge/queue/heartbeat/protocol support as an installed/live integration. Windows, MCP, models and device sync require target-side evidence.
7. Do not patch the current known-good release in place for the next capability wave. Use a dedicated branch/worktree, feature flags, migration backups, canary promotion and same-artifact dual-device verification.


## OWNER SELF-COMMAND ADDENDUM — 2026-10-18
Michael Shmidt's latest additive execution/QA protocol for Studio Shmidt is mirrored at `docs/STUDIO_SHMIDT_SELF_COMMAND_PROTOCOL_20261018_HE.md`. Read it for any Studio/cross-project work, together with ROOT, CURRENT SYNC, and the exact project Source of Truth available via authorized access. Preserve all SOS release/priority/heavy-lane locks above, and the existing `docs/GLOBAL_WORK_GOVERNOR.md`; this addendum does not supersede either. Use the three-layer workflow SOURCE/SPEC → CODE/BEHAVIOR → VISUAL/QA/DELIVERY, with failure+rollback scenario, exact-SHA evidence, peer QA and readback. No autonomous deletion or external uploads of user media; no credits, spending, external messages or duplicate workers. The 122 document scenarios are a *proposed coverage matrix*, not completed tests. No claim of cross-app propagation without platform-specific readback.
