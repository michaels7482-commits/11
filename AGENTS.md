# SOS — Agent Engineering Protocol

This file applies to the entire repository.

## Active product scope — LOCKED
- Current product target is **Android only** until a professional Android release path exists: verified APK, verified AAB, real-device/SIM acceptance, and Google Play submission readiness.
- iPhone/iOS/Apple is a future phase only. Do not spend current implementation, QA, CI or design effort on iOS unless Michael explicitly reopens that scope after the Android goals above are met.
- Canonical source of truth is the private repository `michaels7482-commits/11`, branch `candidate/sos-integrated-2026-09-12`, using its fresh HEAD. Do not assume an old PR or fixed SHA remains canonical after new commits.
- Keep Studio Shmidt separate. Only generic engineering mechanisms may be adapted; never mix product code, branches, APKs, requirements or release truth.

## Product outcome — LOCKED
- Core promise: **"לחיצה אחת כשאין מילים"**.
- Distress Home is traffic-light-first: real dark traffic-light housing, three large round lamps, one secondary management/help action, RTL, Dark Mode, TalkBack, large text/touch targets.
- The red one-press route uses the exact private RED contact chosen while calm. It attempts direct SMS when permitted/available and, in the same user action, opens WhatsApp to the same target with the same message prefilled. Never silently substitute another person.
- The home-screen SOS widget is an approved one-press fast path because the app itself creates the `PendingIntent` that targets the private `QuickHelpActivity`.
- Android static shortcuts are **not** allowed to dispatch SOS directly. A shortcut may open only the tiny exported `LauncherActivity`, which immediately opens the non-exported `HomeActivity`; the user then presses 🔴 inside the app. Never make an exported Activity accept a RED/SOS action that can send or prepare emergency communication, because another app could invoke that exported component.
- `LauncherActivity` is the sole ordinary exported launcher boundary. `HomeActivity`, `QuickHelpActivity`, `MainActivity` and `SmsSentReceiver` remain internal (`exported=false`) except for separately justified platform configuration surfaces such as widget setup.
- WhatsApp consumer flow may require the user to press WhatsApp's Send button; do not use brittle Accessibility/UI automation to fake automatic WhatsApp sending.
- Official/peer services never receive private traffic-light presses automatically.

## Configuration-first future handoff — LOCKED
Basic future management must not require Java edits.
- Text/content: `org-config/content-he.json`.
- Appearance/accessibility: `org-config/theme-he.json`.
- Google Play listing: `org-config/store-listing-he.json`.
- Human entry point: `org-config/EDIT_ME_FIRST_HE.md`.
- One-click Windows apply path: `APPLY_BASIC_CHANGES.cmd`.
- Cross-platform apply path: `python tools/apply_operator_config.py`.
- `python tools/preflight_all.py` is mandatory before any APK/AAB release candidate.
- Theme/content changes must never modify private recipients, one-press recipient identity, SMS permission behavior, emergency routing, encryption, storage or failover rules.

## Evidence before claims
- Do not declare the app, APK, AAB, build, emulator smoke or release healthy/broken without fresh evidence from a path that actually executed.
- Keep these failure classes separate: **CODE FAILURE**, **BUILD/TOOLCHAIN FAILURE**, **GITHUB INFRASTRUCTURE/QUOTA FAILURE**.
- A hosted CI failure before runner allocation is not evidence of a code defect.
- Release evidence must refer to the same relevant source SHA.

## CI RECOVERY / QUOTA FAILOVER — LOCKED
As of 2026-09-12 the GitHub account reached 100% of the included 2,000 GitHub Actions minutes and the additional-spend budget is $0.

1. Stop unnecessary GitHub-hosted retries while the quota/infrastructure condition persists.
2. For `runner_id=0`, zero steps, no allocated runner, or no usable logs, investigate GitHub quota/infrastructure first.
3. Follow the fresh HEAD of `candidate/sos-integrated-2026-09-12`; do not reset to an older PR/SHA merely because hosted CI is unavailable.
4. Continue all work that does not depend on GitHub-hosted runners: code review, local/static checks, Gradle/build-toolchain diagnosis, release-readiness review, documentation and executable local verification.
5. Prefer free local/self-hosted/Codespaces or already-authorized zero-cost build/test/emulator verification when the available environment permits it. Keep the repository private. Do not make it public to obtain Actions minutes.
6. Do not purchase Actions minutes, runners, credits or paid CI.
7. Do not change code merely to make an infrastructure/quota failure disappear.
8. If Michael must perform an unavoidable manual step, give exactly one clear action at a time, with the exact place to click and expected result.
9. When GitHub-hosted Actions becomes available again, run fresh verification on the same relevant HEAD before restoring hosted CI as the primary path: Android APK/AAB build, Product Release QA Gates and Android Emulator Smoke.
10. Do not merge or declare Release until required gates have genuine fresh evidence on the same relevant HEAD.

**Permanent failover rule:** `0 steps / no runner / no logs` ⇒ quota/infrastructure first ⇒ free/local failover ⇒ continue work. A provider blocker is not a project blocker.

## NO PAYMENT CREDENTIALS / NO CREDIT-CARD PATH — LOCKED
This project must remain operable without asking Michael for payment credentials.

- Never enter, request, store, transmit, paste, type, or ask Michael to provide a credit-card number, CVV, debit-card details, bank/payment credential, or billing authorization for development, CI, testing, research, temporary tooling, model access, hosting, or automation.
- Do not activate paid trials that require a card, automatic billing, pay-as-you-go, paid credits, spend budgets above $0, metered add-ons, or any service capable of later charging automatically.
- Prefer local, open-source, self-hosted, genuinely free-tier, or already-authorized zero-cost routes.
- If a provider reaches a quota/paywall/card screen, stop that provider path before payment setup and fail over to the best viable zero-cost route.
- Never make the private repository public, weaken privacy, reduce safety, or lower evidence quality merely to obtain free infrastructure.

## Google Play safety boundary
- `SEND_SMS` is a restricted permission and must remain justified only by the documented physical-safety/emergency-alert core use case.
- Store Listing, Permissions Declaration, prominent in-app disclosure, privacy policy and real behavior must match exactly.
- No `READ_SMS`, `RECEIVE_SMS`, `READ_CONTACTS`, location, microphone, `CALL_PHONE` or Android `INTERNET` permission unless a separately reviewed future requirement explicitly justifies it.
- If Google Play rejects the SEND_SMS exception, do not bypass policy. Use the safe prepared-message route for the Play-distributed variant.

## Physical acceptance boundary
The final SOS product still requires real-device Android testing with SIM/carrier behavior before public release. CI or emulator evidence never substitutes for that physical acceptance boundary. Required cases include permission grant/denial, send success/failure/timeout, no default SMS subscription, dual-SIM, widget one-press routing, static-shortcut safe Home routing, WhatsApp availability/unavailability, RTL, Dark Mode, 130% font and TalkBack.
