# SOS — סדר ביצוע קנוני עד מוצר Android מקצועי

עודכן: 13.09.2026

המטרה: להגיע מהר ככל האפשר ל-Android APK/AAB מקצועיים, בלי להקריב בטיחות, נגישות, פרטיות או יכולת תחזוקה עתידית.

## P0 — SOURCE OF TRUTH / RECONCILIATION
- repo פרטי: `michaels7482-commits/11`
- branch פעיל: `candidate/sos-integrated-2026-09-12`
- BUILD TARGET קפוא נוכחי: `build/sos-rc-2026-09-13-a88ab6b51f1e6c6bb11431eb0d34d2357156d8a8` / `a88ab6b51f1e6c6bb11431eb0d34d2357156d8a8`.
- זהו full-SHA immutable alias; ה-short alias `build/sos-rc-2026-09-13-a88ab6b` מצביע לאותו SHA אך אינו מסלול build קנוני.
- למשוך HEAD/refs טריים לפני שינוי, בדיקה או build.
- כל evidence חייב exact SHA.
- RC קפוא אינו זז; סיכון מוצר/אבטחה/פרובננס מהותי → invalidate → fix candidate → RC חדש.
- RC `7e7295b...` נפסל בגלל floating verification Build Tools; RC `6fa04e9...` נפסל בגלל mutable Codespaces image.

## P1 — ליבת הצלה / one-press
- 🔴 מתוך Home + widget → `QuickHelpActivity`.
- widget הוא one-press אמיתי דרך app-created `PendingIntent`.
- static shortcut → `LauncherActivity` אינרטית → Home; אין direct SOS.
- Home/QuickHelp/Main/SmsSentReceiver נשארים `exported=false`.
- exact private RED target; SMS ישיר + WhatsApp prefilled לאותו יעד/מסר.
- אין picker, target substitution, WhatsApp automation או duplicate SMS.
- SecureStore fail-closed וכל fallback נשאר על אותו יעד.

**Exit:** one-press/security/contact gates PASS.

## P2 — Home / Accessibility
- Home מינימלי ורמזור מרכזי; ללא flashing/pulse/auto-animation.
- RTL, Dark Mode, TalkBack, 130% font, touch targets גדולים.
- Theme/content config-first; שירותים לא-מאומתים quarantine.

**Exit:** Home/theme/org gates PASS.

## P3 — Static gates
- שער יחיד: `python3 tools/preflight_all.py`.
- כולל source/generated cleanliness, policy/store/privacy, SEND_SMS/Play, secure store, one-press, provider/signing isolation, pinned Codespaces image, exact Build Tools 36.0.0, cross-platform hashing, Buddy DEFER gate, Android 16 UI ו-Play readiness.

**Exit:** PREFLIGHT PASS על exact source.

## P4 — APK + AAB
- build entrypoint יחיד: `bash ci/android_candidate_build.sh`.
- כל active provider מריץ קודם `ci/assert_provider_checkout.sh`.
- frozen provider checkout משתמש ב-full-SHA branch alias כדי לקשור גם את שם ה-ref ל-exact SHA המלא.
- סדר: Codespaces → CircleCI → Buildkite → GitLab → Codemagic → Appcircle → Semaphore → Buddy(DEFER) → provider אחר מתאים.
- Codespaces image immutable: `saschpe/android-sdk@sha256:316f22cf82e99c5b9aff0cfd2d7d8a50105943c6a1bb208f237108174de48754`.
- Build/verification tools: Build Tools `36.0.0` בדיוק; אין highest-installed selection.
- Candidate SHA256 = Python hashlib, cross-platform Linux/macOS; אין תלות ב-GNU `sha256sum`.
- Codemagic free macOS M2 יכול להשתמש ב-canonical script; אם SDK 36/Build Tools 36.0.0 חסרים, fail closed.
- Buddy אינו builder פעיל: `exit 89` לפני checkout/build עד שיוכח immutable image binding.
- אין כרטיס, paid trial, pay-as-you-go, public repo או privacy weakening.
- GitHub `runner_id=0/NULL` + no steps/logs = INFRASTRUCTURE/RUNNER, לא code failure.
- אחרי artifact ראשון: `SOS_VERIFY_REPRODUCIBLE=1`.

**Exit:** APK+AAB לא ריקים, SHA256, exact SOURCE_COMMIT, PASS, logs, identity/sdk/perms/signature/16KB evidence.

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
