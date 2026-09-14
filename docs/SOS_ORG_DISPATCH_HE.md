# SOS רמזור — ORG DISPATCH

מעמד: מסמך ניהול execution/controller בלבד. הוא אינו Product Source of Truth ואינו רשאי להזיז את ה-RC הקפוא.

## יעד על
`build → evidence → P4 → P5 → P6`

## מקור אמת מוצר קפוא
- branch: `build/sos-rc-2026-09-13-2f7488a33ceea6a96c7137765b267ee82b5de3b7`
- SHA: `2f7488a33ceea6a96c7137765b267ee82b5de3b7`
- root tree: `7ef7ed2ec73c3caf98089e33b71b4ff983acfb5e`
- controller בלבד: `candidate/sos-integrated-2026-09-12`

## מבנה הנהלה מחייב
### 1. EXECUTION / BUILD
Owner: הקצאת executor אמיתי והפקת build executed על exact RC בלבד.
סדר: PASS artifact קיים → failure evidence → local/Codespaces → Floot fresh quota → external approved provider.
אין research-only ואין build של controller כמוצר.

### 2. PROVIDER / FAILOVER
Owner: מציאת נתיב שמסיר חסם execution בלבד.
כל ספק חייב להיסגר ל-`READY_IF_AUTHORIZED`, `BLOCKED`, `DEFER_CONFLICTING` או `REJECT`.
Hard gates: private repo; no-card; no PAYG/paid trial; artifact retrieval; x86_64 Linux או macOS מתאים; exact-SHA discipline.
אין config עם identifiers מומצאים.

### 3. TOOLCHAIN / CAPSULE
Owner: Android-ready executor.
חובה: JDK17, Gradle 8.13, API 36, Build Tools 36.0.0.
העדפה: pinned Android-ready image/container. אין קבלת Android licenses אוטומטית ללא recorded acceptance.

### 4. QA / EVIDENCE
Owner: P4 fail-closed.
PASS רק מאותה ריצה ועל אותו SHA עם:
- `result=PASS`
- `build.log` לא ריק
- `REPRODUCIBILITY_PASS=1`
- APK + AAB לא ריקים
- SHA256 bindings
- package/version/minSdk/targetSdk/permissions
- APK signature evidence
- no unexpected `.so`
- `zipalign16k=PASS`
- `ARTIFACT_VERIFICATION` schemaVersion 3
- Build Tools 36.0.0
- AAB `UNSIGNED_VERIFIED`
- `playUploadReady=false`
- independent receipt verification
Queue/provider text/launcher exit אינם PASS.

### 5. ROOT CAUSE / RED TEAM
Owner: executed failure בלבד.
שומרים evidence, מסווגים code/product מול toolchain/provider/infrastructure, מוסיפים minimum affected regression/check, ומונעים blind retry או provider-hop שמסתיר כשל קוד אמיתי.

### 6. CONTINUITY / SYNC
Owner: כל delta משמעותי → issue #11 → Drive `SOS_WORK_SYNC_HE`.
GitHub הוא technical SoT; Drive transport/handoff בלבד.
כל upload: write → read-back → verify.

### 7. JANITORIAL / DEDUP
Owner: בזמן המתנה בלבד — dedup, stale/superseded markings, orphan evidence review, config/docs cleanup לוגי.
אסור למחוק valid evidence/history/artifacts ואסור לעכב execution runnable.

### 8. P5
מופעל רק אחרי P4 PASS.
Emulator/UI acceptance: install/launch, one-press safety, permission flows, crash/log review, UI acceptance.

### 9. P6
מופעל רק אחרי P5 PASS.
Physical Android + SIM/carrier acceptance. אין להסיק P6 מאמולטור.

## Canonical execution adapters
- Codespaces: `ci/codespaces_exact_rc_bootstrap.sh`
- Buildkite: `.buildkite/pipeline.yml` → `ci/buildkite_exact_rc_bootstrap.sh`
- External approved provider: `ci/external_exact_rc_bootstrap.sh`
- Product build: `ci/android_candidate_build.sh`

## Verified source checkpoint
Drive: `SOS_RC_2f7488_BUILD_SOURCE_VERIFIED.zip`
SHA256: `23005b730b81000d28c9695569e118747d603d76463f4311fe5e7f674c07a3ec`
Status: independently verified; reuse first; Drive אינו authority.

## Provider decisions
- CircleCI: READY_IF_AUTHORIZED — official Free, no card, private builds supported.
- Buildkite: READY_IF_AUTHORIZED — controller adapter already prepared.
- Codemagic: READY_IF_AUTHORIZED — prepared adapter.
- Harness Cloud: READY_IF_AUTHORIZED — official no-card free build allowance; no ChatGPT connector.
- Semaphore: READY_IF_AUTHORIZED only after current no-card/account terms are reconfirmed at authorization time.
- Bitrise: DEFER_CONFLICTING — official onboarding/pricing evidence conflicts.
- GitLab shared runners: REJECT if payment-card verification is required.
- Woodpecker: REJECT as hosted failover unless a free hosted runner is independently verified; software itself is free/self-hosted.
- Hugging Face Jobs: REJECT for this project due paid compute requirement.
- Replit new worker: BLOCKED_BY_ACCOUNT_ENTITLEMENT from connector result.

## NO-STANDBY
Blocked executor does not end a run. Independent managers continue with provider failover, toolchain prep, QA verification, root-cause work, artifact reconciliation or janitorial work that removes a direct blocker.
Every run must close at least one of: executed PASS/FAIL, blocker removed, new artifact/evidence, exact authorization boundary, or provider decision backed by primary evidence.

## Forbidden
No card. No PAYG. No paid trial/overage. No public repo workaround. No signing/gate weakening. No legacy APK substitution. No false PASS. No competing Source of Truth. UNKNOWN/STALE/CONFLICTING fails closed.
