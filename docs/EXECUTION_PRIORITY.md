# SOS — סדר ביצוע קנוני עד מוצר Android מקצועי

עודכן: 13.09.2026

המטרה: להגיע מהר ככל האפשר ל-Android APK/AAB מקצועיים, בלי להקריב בטיחות, נגישות, פרטיות או יכולת תחזוקה עתידית.

## P0 — SOURCE OF TRUTH / RECONCILIATION
- repo פרטי: `michaels7482-commits/11`
- branch פעיל: `candidate/sos-integrated-2026-09-12`
- BUILD TARGET קפוא נוכחי: `build/sos-rc-2026-09-13-095ea86921828c106214b5ab177c3ce6e49e638a` / `095ea86921828c106214b5ab177c3ce6e49e638a`.
- זהו full-SHA immutable RC.
- למשוך HEAD/refs טריים לפני שינוי, בדיקה או build.
- כל evidence חייב exact SHA.
- RC קפוא אינו זז; סיכון מוצר/אבטחה/פרובננס מהותי → invalidate → fix candidate → RC חדש.
- RC `11b625c8...` הוחלף כי complete nonempty evidence לבדו לא הוכיח שהראיות הקיימות עקביות עם bytes של ה-APK/AAB. ה-RC הנוכחי מפרש מחדש remote verification JSON, בודק SHA256SUMS מול הארטיפקטים, מחייב build-log PASS marker עם exact source SHA ו-BUILD_STATUS source binding, ונכשל-סגור על כל inconsistency.
- RC `36110e5d...` הוחלף כי idempotent Codespaces publication אימת source/status/reproducibility ואת bytes של APK/AAB אבל לא חייב את כל סט הראיות הלא-ריק על artifact branch קיים. ה-RC הבא חייב complete nonempty remote evidence לפני idempotent PASS.
- RC `30138b81...` הוחלף כי process-resilient SMS failure callback דיווח `RETRY_GUARD_CLEARED=1` בלי לבדוק אם synchronous clear באמת נשמר. ה-RC הנוכחי בודק את תוצאת ה-clear, מדווח success/failure באופן אמין, ונועל זאת ב-gate ייעודי; אין auto-retry.
- RC `08c1ccae...` נפסל כי clock rollback ב-RecentDispatchGuard טופל כ-expiry רגיל ועלול היה לפתוח חלון duplicate SMS אחרי process death; ה-RC הנוכחי נכשל-סגור גם על clock rollback וגם על כשל clear של guard שפג תוקף.
- RC `33d9379...` הוחלף כי Codespaces publisher אפשר build log אופציונלי למרות חוזה P4; ה-RC הנוכחי מחייב `BUILD_LOG.txt` לא-ריק ונועל זאת ב-gate. runtime לא השתנה.
- RC `99bf95d...` הוחלף כי image הבנייה הקודם לא הוכיח במפורש Build Tools 36.0.0 ובגלל toolchain gate ישן; runtime לא השתנה.
- RC `bd9a08a...` הוחלף כדי לאחד את כל ספקי ה-failover הפעילים ל-one-run reproducible; RC `908b5a6b...` fast-build/first-match artifacts; RC `6697ca89...` shared artifact branch + force-push; RC `8adc447f...` evidence-publication gap; RC `931b2d5...` persistence success illusion; RC `95532d0...` unsigned claim ללא proof; RC `342bb692...` floating tools/optional zipalign; RC `a88ab6b...` best-effort zipalign; RC `7e7295b...` floating verification tools; RC `6fa04e9...` mutable image.

## P1 — ליבת הצלה / one-press
- 🔴 מתוך Home + widget → `QuickHelpActivity`.
- widget הוא one-press אמיתי דרך app-created `PendingIntent`.
- static shortcut → `LauncherActivity` אינרטית → Home; אין direct SOS.
- Home/QuickHelp/Main/SmsSentReceiver נשארים `exported=false`.
- exact private RED target; SMS ישיר + WhatsApp prefilled לאותו יעד/מסר.
- אין picker, target substitution, WhatsApp automation או duplicate SMS.
- RecentDispatchGuard persistence fail-closed; כשל שמירה חוסם direct SMS באותו ניסיון.
- RecentDispatchGuard clock rollback fail-closed; `age < 0` נשאר guarded ולא נחשב expiry. guard שפג תוקף נחשב expired רק אם clear סינכרוני הצליח.
- process-resilient SMS callback מדווח retry-guard clear רק אם ה-clear הסינכרוני הצליח; כשל clear נשאר guarded ומדווח בנפרד.
- SecureStore fail-closed וכל fallback נשאר על אותו יעד.
- שינויי המעגל הפרטי transactional; כשל makePrimary/removeContact אינו מוצג כהצלחה.

**Exit:** one-press/security/contact/duplicate-guard/clock-rollback/callback-evidence/transactional-mutation gates PASS.

## P2 — Home / Accessibility
- Home מינימלי ורמזור מרכזי; ללא flashing/pulse/auto-animation.
- RTL, Dark Mode, TalkBack, 130% font, touch targets גדולים.
- Theme/content config-first; שירותים לא-מאומתים quarantine.

**Exit:** Home/theme/org gates PASS.

## P3 — Static gates
- שער יחיד: `python3 tools/preflight_all.py`.
- כולל source/generated cleanliness, policy/store/privacy, SEND_SMS/Play, secure store, one-press, duplicate-dispatch persistence + clock rollback fail-closed, truthful SMS receiver evidence, transactional private-circle feedback, provider/signing isolation, full-SHA binding, one-click reproducible + complete + immutable Codespaces publication, mandatory build-log publication, complete nonempty + internally consistent evidence on existing immutable artifact branch before idempotent PASS, reproducible active failovers, proven pinned Android36/BuildTools36/JDK17 image, exact Build Tools 36.0.0, mandatory 16KB zipalign, byte-level unsigned AAB proof, Python hashlib, canonical final-output selection, Buddy DEFER gate, Android 16 UI ו-Play readiness.
- `check_failover_configs.py` ו-`check_toolchain_contract.py` אוסרים את ה-image הישן, shared artifact branch, force-push ו-first-match artifacts.
- `check_codespaces_artifact_contract.py` מחייב `BUILD_LOG.txt` ממקור `$DIST/build.log`, אוסר silent optional copy, ומחייב complete nonempty + content-consistent remote evidence verification במסלול idempotent.
- `check_recent_dispatch_guard.py` מחייב clock rollback ו-expiry-clear failure fail-closed.
- `check_sms_receiver_evidence.py` מחייב checked clear result, truthful clear-success/clear-failure evidence ואוסר send/retry מתוך callback receiver.

**Exit:** PREFLIGHT PASS על exact source.

## P4 — APK + AAB
- build entrypoint יחיד: `bash ci/android_candidate_build.sh`.
- כל active provider מריץ קודם `ci/assert_provider_checkout.sh`.
- frozen provider checkout משתמש ב-full-SHA branch.
- סדר: Codespaces → CircleCI → Buildkite → Codemagic → Appcircle → Semaphore → Buddy(DEFER) → provider אחר מתאים.
- GitLab direct CI מול GitHub external private repo אינו חלק מהמסלול Free הפעיל; התיעוד הרשמי העדכני מציב CI/CD for external repositories ב-Premium/Ultimate.
- כל active provider דורש `SOS_VERIFY_REPRODUCIBLE=1` באותה ריצה.
- Linux container image קנוני: `ghcr.io/redmadrobot/android/android-sdk:36-ndk-26.2.11394342-20260805@sha256:5ba2f1b929d3792784c451ccf05ad48bcd2662d05110ef557d693148e570c6f7`.
- מקור ה-image מתעד JDK 17 + Android SDK 36 + Build Tools 36.0.0; Codespaces/CircleCI/Buildkite/Semaphore נעולים לאותו digest.
- Android bootstrap נשאר fail-closed fallback בלבד; אין קבלת רישיונות שקטה.
- Codespaces artifact branch immutable per full SHA; force-push אסור.
- Codespaces publication נפסל אם `build.log` חסר/ריק; published branch חייב לכלול `BUILD_LOG.txt`.
- אם artifact branch לאותו SHA כבר קיים, idempotent PASS מותר רק אחרי complete nonempty evidence check, binding ל-SHA הנכון, remote verification JSON + SHA256SUMS + build-log content consistency, reproducibility PASS והשוואת APK/AAB byte-for-byte ל-build המקומי המאומת.
- Build + shared verifier: Build Tools 36.0.0 exact; aapt2/apksigner/zipalign חובה.
- `ARTIFACT_VERIFICATION.json`: schemaVersion 3, buildToolsVersion=36.0.0, zipalign16k=PASS, aabSignatureState=UNSIGNED_VERIFIED, playUploadReady=false.
- Candidate AAB נפסל אם קיימים JAR signature entries תחת `META-INF`.
- publisher בוחר רק final canonical outputs, לא FIRST_BUILD.
- SHA256 = Python hashlib.
- אין כרטיס, paid trial, pay-as-you-go, public repo או privacy weakening.
- GitHub `runner_id=0/NULL` + no steps/logs = INFRASTRUCTURE/RUNNER, לא code failure.
- Floot native/VM ו-Replit אינם רשאים להפוך למסלול קנוני אם הם דורשים rewrite, wrapper או source-of-truth מתחרה.

**Exit:** reproducible APK+AAB, exact SHA, PASS, nonempty build log, identity/sdk/perms/signature/16KB/unsigned-AAB evidence.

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

## NO-STANDBY / NO-CLICK-BACK
אם builder חסום: עוברים לספק הבא באותה ריצה או מבצעים עבודה ישירה שמקדמת P1–P4. כל provider research מסתיים APPLY/REJECT/DEFER. אין feature צדדי לפני APK/AAB אלא אם הוא פותר blocker או release risk מהותי. אין להחזיר למיכאל בקשת לחיצה/בחירת CI/branch/tool כברירת מחדל; פעולה שלו היא מוצא אחרון בלבד אחרי שמוצו מסלולים אוטונומיים מחוברים וחינמיים.
