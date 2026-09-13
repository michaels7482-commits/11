# SOS — סדר ביצוע קנוני עד מוצר Android מקצועי

עודכן: 13.09.2026

המטרה: להגיע מהר ככל האפשר ל-Android APK/AAB מקצועיים, בלי להקריב בטיחות, נגישות, פרטיות או יכולת תחזוקה עתידית.

## P0 — SOURCE OF TRUTH / RECONCILIATION
- repo פרטי: `michaels7482-commits/11`
- branch פעיל: `candidate/sos-integrated-2026-09-12`
- BUILD TARGET קפוא נוכחי: `build/sos-rc-2026-09-13-908b5a6b4d5be96d9c1197b4594771e87d38e2cd` / `908b5a6b4d5be96d9c1197b4594771e87d38e2cd`.
- זהו full-SHA immutable RC.
- למשוך HEAD/refs טריים לפני שינוי, בדיקה או build.
- כל evidence חייב exact SHA.
- RC קפוא אינו זז; סיכון מוצר/אבטחה/פרובננס מהותי → invalidate → fix candidate → RC חדש.
- RC `6697ca89...` נפסל בגלל shared artifact branch + force-push race; RC `8adc447f...` בגלל evidence-publication gap; RC `931b2d5...` בגלל UI success illusion after private-circle persistence rollback; RC `95532d0...` בגלל AAB unsigned claim ללא byte-level proof; RC `342bb692...` בגלל shared verifier floating tools/optional zipalign; RC `a88ab6b...` best-effort zipalign; RC `7e7295b...` floating verification Build Tools; RC `6fa04e9...` mutable Codespaces image.

## P1 — ליבת הצלה / one-press
- 🔴 מתוך Home + widget → `QuickHelpActivity`.
- widget הוא one-press אמיתי דרך app-created `PendingIntent`.
- static shortcut → `LauncherActivity` אינרטית → Home; אין direct SOS.
- Home/QuickHelp/Main/SmsSentReceiver נשארים `exported=false`.
- exact private RED target; SMS ישיר + WhatsApp prefilled לאותו יעד/מסר.
- אין picker, target substitution, WhatsApp automation או duplicate SMS.
- RecentDispatchGuard persistence הוא fail-closed: אם guard לא נשמר, direct SMS באותו ניסיון חסום ונשארים prepared user-mediated fallbacks בלבד.
- SecureStore fail-closed וכל fallback נשאר על אותו יעד.
- שינויי המעגל הפרטי חייבים transactional persistence; כשל makePrimary/removeContact אינו מוצג כהצלחה וה-UI חייב להודיע שהמצב הקודם נשאר.

**Exit:** one-press/security/contact/duplicate-guard/transactional-mutation gates PASS.

## P2 — Home / Accessibility
- Home מינימלי ורמזור מרכזי; ללא flashing/pulse/auto-animation.
- RTL, Dark Mode, TalkBack, 130% font, touch targets גדולים.
- Theme/content config-first; שירותים לא-מאומתים quarantine.

**Exit:** Home/theme/org gates PASS.

## P3 — Static gates
- שער יחיד: `python3 tools/preflight_all.py`.
- כולל source/generated cleanliness, policy/store/privacy, SEND_SMS/Play, secure store, transactional private-circle UI feedback, one-press, duplicate-dispatch persistence, provider/signing isolation, full-SHA binding, complete+immutable per-SHA Codespaces artifact publication, pinned Codespaces image, exact Build Tools 36.0.0 גם ב-build וגם ב-shared verifier, mandatory 16KB zipalign, byte-level unsigned AAB proof, Python hashlib, Buddy DEFER gate, Android 16 UI ו-Play readiness.

**Exit:** PREFLIGHT PASS על exact source.

## P4 — APK + AAB
- build entrypoint יחיד: `bash ci/android_candidate_build.sh`.
- כל active provider מריץ קודם `ci/assert_provider_checkout.sh`.
- frozen provider checkout משתמש ב-full-SHA branch כדי לקשור את שם ה-ref ל-exact SHA המלא.
- סדר: Codespaces → CircleCI → Buildkite → GitLab → Codemagic → Appcircle → Semaphore → Buddy(DEFER) → provider אחר מתאים.
- Codespaces image immutable: `saschpe/android-sdk@sha256:316f22cf82e99c5b9aff0cfd2d7d8a50105943c6a1bb208f237108174de48754`.
- Build + shared verifier: Build Tools `36.0.0` בדיוק; `aapt2`, `apksigner` ו-`zipalign` כולם חובה; אין highest-installed/PATH fallback.
- `ARTIFACT_VERIFICATION.json`: schemaVersion 3, `buildToolsVersion=36.0.0`, `zipalign16k=PASS`, `aabSignatureState=UNSIGNED_VERIFIED`.
- Candidate AAB נפסל אם קיימים JAR signature entries תחת `META-INF` (`.SF/.RSA/.DSA/.EC`).
- 16KB evidence: `zipalign -c -P 16 -v 4` חייב PASS; אין מסלול `NOT_RUN` שמסתיים ב-PASS.
- Candidate/published SHA256 = Python hashlib.
- Codespaces מפרסם רק לענף immutable `artifacts/sos-codespaces-<FULL_SOURCE_SHA>`; force-push אסור כדי למנוע stale-worker overwrite.
- publisher משמר ומאמת מחדש את full evidence pack לפני push.
- Codemagic free macOS M2 יכול להשתמש ב-canonical script; אם SDK 36/Build Tools 36.0.0 המלאים חסרים, fail closed.
- Buddy אינו builder פעיל: `exit 89` לפני checkout/build עד שיוכח immutable image binding.
- אין כרטיס, paid trial, pay-as-you-go, public repo או privacy weakening.
- GitHub `runner_id=0/NULL` + no steps/logs = INFRASTRUCTURE/RUNNER, לא code failure.
- אחרי artifact ראשון: `SOS_VERIFY_REPRODUCIBLE=1`.

**Exit:** APK+AAB לא ריקים, SHA256, exact SOURCE_COMMIT, PASS, logs, identity/sdk/perms/signature/mandatory 16KB + unsigned-AAB evidence.

## P5 — Emulator
- Launcher→Home; Home RED→QuickHelp; widget→QuickHelp; static shortcut→Home בלבד.
- RTL/Dark/130%/TalkBack בסיסי; permission/fallback smoke.
- אין SIM/carrier claim מתוך emulator.

## P6 — Real device / SIM
- Android אמיתי; single/dual/no-default SIM; SEND_SMS allow/deny; SMS success/failure/timeout; WhatsApp standard/business/absent; reboot/widget persistence; Android 15/16 ככל שנגיש.

**Exit:** physical acceptance evidence.

## P7 — Google Play
- applicationId `app.lomehakim.sos`; compile/target 36.
- signed AAB רק דרך protected signed-release path.
- SEND_SMS רק physical safety/emergency alerts ובהתאמה מלאה ל-disclosure/privacy/store/data safety/declaration.
- Play reject → no bypass; prepared-SMS fallback.

## P8 — handoff
- operator config/edit scripts; safety routing/permissions/storage אינם editable דרך Theme.
- repo נשאר private; הרשאות עתידיות מבוקרות.

## NO-STANDBY
אם builder חסום: עוברים לספק הבא באותה ריצה או מבצעים עבודה ישירה שמקדמת P1–P4. כל provider research מסתיים APPLY/REJECT/DEFER. אין להוסיף feature צדדי לפני APK/AAB אלא אם הוא פותר blocker או release risk מהותי.
