# SOS — מקור אמת לשחרור

עודכן: 13.09.2026

מסמך זה הוא מקור האמת התפעולי לפרויקט „לא מחכים לקצה”. קוד וראיות Build קודמות לכל ניסוח במסמך.

## 1. מקור אמת ומועמד Build

- מאגר פרטי: `michaels7482-commits/11`
- ענף פיתוח קנוני: `candidate/sos-integrated-2026-09-12`
- בכל ריצה מושכים HEAD טרי; אין SHA קבוע שמחליף את הענף הקנוני.
- BUILD TARGET הקפוא הנוכחי: `build/sos-rc-2026-09-13-bded12e6c65b1ad3b22dcd004d4a78ca026e28c7` ב-SHA `bded12e6c65b1ad3b22dcd004d4a78ca026e28c7`.
- זהו full-SHA immutable RC; artifact שייך תמיד ל-SHA הקפוא שנבנה בפועל, לא ל-HEAD עתידי של candidate.
- RC `54fbf2ed...` הוחלף לאחר השלמת runtime safety ב-candidate: `canonicalPhone` נגזר לפני duplicate-guard persistence ומשמש גם כאשר persistence נכשל; explicit resend עובר ישירות למסלול שמחייב fresh guard ללא clear מקדים; וכשל synchronous clear אחרי confirmed failure נשאר guarded ומדווח ככשל במקום `RETRY_ARMED`. `check_recent_dispatch_guard.py` מחייב את סדר הפעולות ואת סמני הראיה. זה שינוי runtime בטיחותי ולכן נוצר RC חדש.
- RC `7a23c0b1...` הוחלף לאחר Red-Team של exact-target routing: direct SMS השתמש במספר השמור כפי שהוא, בעוד WhatsApp הפעיל normalization נפרד שהמיר מספר מקומי המתחיל `0` ל-`972...`. בישראל שני הייצוגים בדרך כלל מגיעים לאותו אדם, אך במוצר SOS אין להסתמך על כך, ובמספר זר מקומי הדבר עלול להוביל ל-endpoint שונה. ה-RC הנוכחי מוסיף `PhoneTargetCanonicalizer`: לפני persistence של duplicate guard נבחר endpoint קנוני אחד; אותו endpoint בדיוק משמש direct SMS, prepared SMS, WhatsApp והחייגן. מספר בינלאומי חייב להיות מפורש `+country...` או `00country...`; מספר ישראלי מקומי 9–10 ספרות מומר ל-`+972`; bare ambiguous numbers ו-`+0...`/`00 0...` נכשלים-סגור ללא שליחה אוטומטית. נוסף gate ייעודי, ו-`check_one_press_contract.py` עודכן לדרוש את אותו canonical endpoint. runtime safety השתנה ולכן נוצר RC חדש.
- RC `e8edab9c...` הוחלף לאחר שנוסף מסלול GitHub-hosted P4 חדש וננעל ב-gate קנוני: hosted build הוא frozen-RC-only, דורש `SOS_VERIFY_REPRODUCIBLE=1` + `SOS_REQUIRE_FROZEN_RC=1`, JDK 17, actions מקובעים ל-commit SHA, canonical build entrypoint ו-exact-SHA evidence. `tools/check_hosted_rc_workflow.py` מחובר ל-`tools/preflight_all.py`. יצירת RC `7a23c0b1...` ויצירת RC `54fbf2ed...` הפעילו את hosted workflow בפועל, אך בשני המקרים ה-job הסתיים לפני הקצאת runner עם `steps=null` ו-`logs=null`; זה INFRASTRUCTURE/QUOTA ולא code failure. אין retry עיוור.
- RC `095ea869...` הוחלף לאחר Red-Team של failover usage/provenance: CircleCI, Buildkite, Codemagic ו-Appcircle עדיין אפשרו build אוטומטי של `candidate`, ו-Semaphore לא סינן branch. ה-RC הבא הוסיף `SOS_REQUIRE_FROZEN_RC=1` לשער הקנוני ולכל ספק P4 פעיל, הסיר candidate triggers מהספקים שתומכים בסינון, הוסיף Semaphore `run.when` ל-full-SHA RC בלבד, ונעל את החוזה בשני gates. Codespaces גם דורש frozen RC. runtime לא השתנה.
- RC `11b625c8...` הוחלף לאחר Red-Team נוסף ל-idempotent Codespaces publication: הוא כבר חייב complete nonempty evidence על artifact branch קיים, אך לא פירש מחדש את תוכן `ARTIFACT_VERIFICATION.json`, `SHA256SUMS.txt` ו-`BUILD_LOG.txt`. ה-RC הבא חייב consistency אמיתי: verification JSON חייב לקשור את hashes של ה-APK/AAB המרוחקים, SHA256SUMS חייב לקשור את אותם קבצים, build log חייב להכיל `SOS_ANDROID_BUILD_PASS` עם exact source SHA, ו-BUILD_STATUS חייב לקשור את אותו SHA. evidence לא-עקבי נכשל-סגור. runtime לא השתנה.
- RC `36110e5d...` הוחלף לאחר Red-Team ל-idempotent Codespaces publication: המסלול של artifact branch שכבר קיים אימת source/status/reproducibility ואת bytes של APK/AAB, אבל לא חייב את כל סט הראיות הלא-ריק לפני PASS. ה-RC הבא חייב כל remote evidence file החיוני — כולל `BUILD_LOG.txt`, manifest, hashes, badging/signature/metadata/16KB/reproducibility וגם שני ה-artifacts — להיות קיים ולא-ריק לפני `CODESPACES_ARTIFACT_ALREADY_EXISTS_VERIFIED`, ונעל זאת ב-static gate. runtime לא השתנה.
- RC `30138b81...` הוחלף לאחר שנמצא שה-SmsSentReceiver דיווח `RETRY_GUARD_CLEARED=1` גם בלי לבדוק אם `SharedPreferences.commit()` הצליח. ה-RC הנוכחי מדווח clear success רק על commit אמיתי, מדווח `RETRY_GUARD_CLEAR_FAILED=1` אחרת, ונועל זאת ב-gate חדש. אין auto-retry בשני המצבים.
- RC `08c1ccae...` נפסל לאחר Red-Team ל-RecentDispatchGuard: clock rollback (`System.currentTimeMillis()` moving backwards) טופל קודם כה-expiry רגיל ועלול היה לאפשר חלון duplicate SMS אחרי process death. ה-RC הנוכחי נכשל-סגור על clock rollback וגם כאשר ניקוי guard שפג תוקף אינו נשמר. נוסף gate שמונע regression.
- RC `33d9379...` הוחלף לאחר שנמצא ש-Codespaces publisher עדיין אפשר `BUILD_LOG.txt` אופציונלי, בניגוד לחוזה P4 המחייב build log. ה-RC הנוכחי דורש build log לא-ריק לפני publication ונועל זאת ב-static gate. ה-runtime לא השתנה.
- RC `99bf95d...` הוחלף כ-Build Target לאחר שנמצא שה-image הקודם לא הוכיח במפורש Build Tools 36.0.0, ובנוסף `check_toolchain_contract.py` נשאר עם חוזה artifact ישן. ה-runtime לא השתנה.
- ה-RC הנוכחי נועל image ציבורי immutable שמקורו מתעד JDK 17 + Android SDK 36 + Build Tools 36.0.0: `ghcr.io/redmadrobot/android/android-sdk:36-ndk-26.2.11394342-20260805@sha256:5ba2f1b929d3792784c451ccf05ad48bcd2662d05110ef557d693148e570c6f7`.
- RC `bd9a08a...` הוחלף כדי לאחד את כל ספקי ה-failover הפעילים ל-one-run reproducible.
- RC `908b5a6b...` הוחלף כי Codespaces עוד היה fast-build כברירת מחדל וה-publisher בחר first-match artifacts.
- RC `6697ca89...` נפסל בגלל shared artifact branch + force-push race.
- RC `8adc447f...` נפסל בגלל evidence-publication gap; runtime safety fix ממנו נשמר בכל RC חדש.
- RC `931b2d5...` נפסל בגלל UI success illusion אחרי private-circle persistence rollback.
- RC `95532d0...` נפסל בגלל AAB unsigned claim ללא byte-level proof.
- RC `342bb692...` נפסל בגלל shared verifier floating tools/optional zipalign.
- RC `a88ab6b...` נפסל בגלל best-effort 16KB zipalign.
- RC `7e7295b...` נפסל בגלל floating verification Build Tools.
- RC `6fa04e9...` נפסל בגלל mutable Codespaces image.
- RC קפוא אינו זז. סיכון מוצר/אבטחה/פרובננס מהותי פוסל RC; מתקנים candidate ורק אז יוצרים RC חדש.

## 2. P1 — one-press safety truth

- לחיצה 🔴 מתוך Home הפנימי → `QuickHelpActivity`.
- home-screen widget → `QuickHelpActivity` ישירות באמצעות app-created `PendingIntent`; זה fast path one-press מאושר.
- Android static shortcut אינו מפעיל SOS ישירות: הוא פותח `LauncherActivity` אינרטית → `HomeActivity`, ואז נדרשת לחיצה 🔴.
- `HomeActivity`, `QuickHelpActivity`, `MainActivity` ו-`SmsSentReceiver` הם `exported=false`.
- יעד RED פרטי מדויק נבחר מראש בזמן רגוע.
- לפני dispatch נבחר endpoint טלפון קנוני אחד; direct SMS, prepared SMS, WhatsApp והחייגן משתמשים באותו endpoint בדיוק. מספר עמום נכשל-סגור לפני duplicate-guard persistence וללא שליחה אוטומטית.
- אותה פעולה מנסה SMS ישיר ופותחת WhatsApp לאותו יעד עם אותה הודעה מוכנה.
- אין channel picker, target substitution או WhatsApp UI automation.
- callback SMS חד-פעמי; recreation/timeout אינם שולחים SMS נוסף.
- duplicate-dispatch guard חייב להישמר fail-closed; כשל persistence מבטל direct SMS באותו ניסיון ומשאיר רק ערוצים user-mediated מוכנים.
- clock rollback אינו נחשב expiry: guard נשאר פעיל. גם אם guard ישן עבר את חלון 45 השניות אבל `clear()` הסינכרוני נכשל, נשארים guarded ולא שולחים direct SMS נוסף אוטומטית.
- process-resilient SMS failure callback מנקה guard רק אם synchronous clear הצליח; evidence אינו רשאי לדווח clear success על כשל persistence.
- שינויי המעגל הפרטי (`makePrimary`, `removeContact`, clear, target selection) transactional; כשל שמירה מחזיר את המצב הקודם וה-UI מודיע שהשינוי לא נשמר.
- SecureStore/Keystore fail-closed; no-SIM/permission/transport/WhatsApp failures נשארים על אותו יעד ומפעילים fallback בטוח.

## 3. P2–P3 — Home / Accessibility / Static gates

- Home ממוקד, רמזור מרכזי, ללא flashing/pulse/auto-animation.
- RTL, Dark Mode, TalkBack, large text/touch targets.
- Theme/Content/Store config-first; support contacts לא-מאומתים נשארים quarantine.
- שער יחיד לפני build: `python3 tools/preflight_all.py`.
- preflight כולל source/generated cleanliness, policy/store/privacy, SEND_SMS/Play, secure store, one-press, canonical phone target binding, duplicate-dispatch persistence, clock-rollback fail-closed, truthful SMS receiver evidence, transactional private-circle feedback, provider/signing isolation, full-SHA binding, frozen-RC-only P4 provider binding, one-click reproducible + complete + immutable Codespaces publication, mandatory published build log, complete nonempty + internally consistent evidence on idempotent publication, hosted frozen-RC workflow gate, reproducible active failovers, proven pinned Android toolchain image, exact Build Tools 36.0.0, mandatory 16KB zipalign, byte-level unsigned AAB proof, Python hashlib, canonical final-output selection, Buddy DEFER gate, Android 16 UI ו-Play readiness.
- `check_phone_target_canonicalization.py` מחייב endpoint קנוני אחד לפני duplicate guard, reuse across direct SMS/prepared SMS/WhatsApp/dialer, failure-closed למספר עמום, ואוסר raw `sendTextMessage(contact.phone)` ו-normalization נפרד של WhatsApp.
- `check_failover_configs.py` מחייב את כל ספקי P4 הפעילים להיות frozen-RC-only בנוסף ל-exact checkout/reproducibility.
- `check_failover_reproducibility.py` מחייב reproducibility + frozen-RC mode באותה ריצה לכל ספק P4 פעיל.
- `check_codespaces_artifact_contract.py` מחייב `BUILD_LOG.txt` שמקורו ב-`$DIST/build.log`, אוסר silent optional copy, ומחייב existing immutable artifact branch לעבור complete nonempty evidence verification וגם content-consistency verification לפני idempotent PASS.
- `check_hosted_rc_workflow.py` מחייב hosted P4 להיות frozen-RC-only, reproducible, pinned-actions, JDK17, canonical-build ו-exact-SHA evidence; הוא חלק מ-`preflight_all.py`.
- `check_recent_dispatch_guard.py` מחייב clock rollback ו-expiry-clear failure fail-closed.
- `check_sms_receiver_evidence.py` מחייב checked clear result, truthful success/failure markers ואוסר SMS send/retry מתוך callback receiver.
- אין PASS ללא execution evidence על אותו SHA.

## 4. P4 — Build truth

פקודת build יחידה: `bash ci/android_candidate_build.sh`.

חובה להפיק על אותו SHA:
- reproducible APK + AAB אמיתיים ולא ריקים.
- `SOURCE_COMMIT.txt`, `status.txt` עם PASS ו-build log לא-ריק.
- `REPRODUCIBILITY_PASS=1` באותו provider run.
- כל ספק P4 פעיל חייב `SOS_REQUIRE_FROZEN_RC=1`; moving candidate אינו build target חוקי של מסלול P4.
- Lint PASS, package/version/minSdk/targetSdk/permissions/signature evidence.
- SHA-256 ל-APK+AAB.
- no unexpected native `.so`; 16KB zipalign evidence חובה.
- `ARTIFACT_VERIFICATION.json`: schemaVersion 3, `buildToolsVersion=36.0.0`, `zipalign16k=PASS`, `aabSignatureState=UNSIGNED_VERIFIED`, `playUploadReady=false`.
- publisher בוחר רק `LO_MEHAKIM_SOS_TEST_<SHORT_SHA>.apk` ו-`LO_MEHAKIM_SOS_UNSIGNED_TEST_<SHORT_SHA>.aab`; FIRST_BUILD אינו publish source.
- Codespaces publisher חייב לסרב publication אם `build.log` חסר/ריק, ולפרסם אותו כ-`BUILD_LOG.txt`.
- אם immutable artifact branch לאותו SHA כבר קיים, idempotent PASS מותר רק אם כל evidence/artifact חובה קיים ולא-ריק, manifest/status קשורים ל-SHA הנכון, verification JSON ו-SHA256SUMS עקביים עם bytes של ה-APK/AAB, build log מכיל exact source PASS marker, reproducibility PASS וה-APK/AAB המרוחקים זהים byte-for-byte ל-build המקומי המאומת.
- Codespaces publication הוא לענף immutable `artifacts/sos-codespaces-<FULL_SOURCE_SHA>` ללא force-push.

Toolchain locked: AGP 8.11.1 + Gradle 8.13 + JDK 17 + compile/target 36 + Build Tools 36.0.0. Linux container paths משתמשים ב-image המוכח והקפוא לעיל. Android bootstrap נשאר fail-closed בלבד למקרה שרכיב באמת חסר ואינו מקבל רישיונות בשקט. `aapt2`/`apksigner`/`zipalign` exact; hashing ב-Python `hashlib`.

## 5. CI / Build failover

GitHub job עם `runner_id=0/NULL`, `steps=[]/null` וללא logs = INFRASTRUCTURE/RUNNER, לא CODE FAILURE.

סדר פעיל: Codespaces → GitHub-hosted-if-capacity → CircleCI → Buildkite → Codemagic → Appcircle → Semaphore.
- Codespaces: frozen-RC-only, one-click reproducible, proven immutable toolchain image, immutable per-SHA artifact branch, mandatory build log publication, complete + internally consistent evidence verification גם במסלול idempotent של branch קיים.
- GitHub-hosted P4: frozen-RC-only, reproducible, pinned actions, canonical build; אם job נופל לפני steps/logs הוא Infrastructure/Quota ואסור retry עיוור. על RC `54fbf2ed...` run `34756490352` הסתיים ללא steps/logs ואפס artifacts.
- CircleCI/Buildkite/Codemagic/Appcircle/Semaphore: frozen-RC-only; candidate auto-build הוסר/נחסם. כל ספק פעיל דורש `SOS_VERIFY_REPRODUCIBLE=1` + `SOS_REQUIRE_FROZEN_RC=1` דרך canonical source gate.
- CircleCI/Buildkite/Semaphore משתמשים באותו image digest מוכח.
- Codemagic/Appcircle דורשים reproducibility באותה ריצה גם כאשר הם אינם משתמשים ב-container הזה.
- CircleCI Free: private/no-card לפי התיעוד העדכני; config repo קיים, אך חיבור repo פרטי דורש authorization חיצוני אם אינו מחובר כבר.
- Buildkite Free: no-card; config repo קיים, אך חיבור repo פרטי דורש authorization חיצוני אם אינו מחובר כבר.
- Codemagic individual: free macOS M2 minutes; missing exact SDK/Build Tools → fail closed; private repo דורש authorization חיצוני אם אינו מחובר כבר.
- Appcircle/Semaphore נשארים failover רק כאשר מסלול private/no-card מאומת ומחובר.
- GitLab direct CI מול GitHub external private repo = REJECT למסלול Free הפעיל: `.gitlab-ci.yml` נשאר dormant template בלבד.
- Buddy = DEFER עד שיוכח immutable image binding והיעדר billing conflict.
- Floot native/VM ו-Replit אינם מסלולי Android קנוניים אם הם דורשים wrapper/rewrite/source-of-truth מתחרה.
- Hugging Face Jobs rejected pay-as-you-go; Vercel connector הנוכחי אינו generic Android worker.

Candidate AAB הוא `UNSIGNED_TEST` ואינו Play upload candidate.

## 6. Signed Release / Google Play

- signed release רק דרך `ci/android_signed_release.sh` וה-workflow המוגן.
- release secrets אינם זמינים ל-candidate/failover builders.
- APK/AAB certificate SHA256 חייב להתאים ל-release keystore.
- applicationId: `app.lomehakim.sos`; compile/target SDK 36.
- `SEND_SMS` רק תחת use case `Physical safety/emergency alerts to send SMS` ובהתאמה מלאה ל-behavior/disclosure/Store/Privacy/Data Safety/Permissions Declaration.
- אם Play דוחה: אין עקיפה; prepared-SMS Play-safe fallback.

## 7. Runtime / physical acceptance

אין release ציבורי לפני evidence על מכשיר Android אמיתי: Launcher→Home, Home RED→QuickHelp, widget one-press, static shortcut safety, SEND_SMS allow/deny, single/dual/no-default SIM, SMS success/failure/timeout, WhatsApp standard/business/absent, reboot/widget persistence, RTL/Dark/130%/TalkBack. Emulator אינו תחליף ל-SIM/carrier acceptance.

## 8. ניהול ומסירה

מקורות ניהול: `org-config/content-he.json`, `org-config/theme-he.json`, `org-config/store-listing-he.json`, `org-config/EDIT_ME_FIRST_HE.md`, `APPLY_BASIC_CHANGES.cmd`, `python tools/apply_operator_config.py`. Theme/content אינם רשאים לשנות יעד SOS, routing בטיחותי, SEND_SMS, fallback, הצפנה או SecureStore.

## כלל עליון

הוכחה לפני הכרזה. חסם של ספק אינו חסם של הפרויקט. NO-CLICK-BACK: אין להעביר למיכאל ניהול CI/Gradle/YAML/billing או בקשת לחיצה כברירת מחדל. פעולה של בעל החשבון היא מוצא אחרון בלבד אחרי שמוצו מסלולים אוטונומיים מחוברים וחינמיים; וגם אז מחזירים פעולה אחת בלבד.