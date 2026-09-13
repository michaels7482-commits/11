# SOS — מקור אמת לשחרור

עודכן: 13.09.2026

מסמך זה הוא מקור האמת התפעולי לפרויקט „לא מחכים לקצה”. קוד וראיות Build קודמות לכל ניסוח במסמך.

## 1. מקור אמת ומועמד Build

- מאגר פרטי: `michaels7482-commits/11`
- ענף פיתוח קנוני: `candidate/sos-integrated-2026-09-12`
- בכל ריצה מושכים HEAD טרי; אין SHA קבוע שמחליף את הענף הקנוני.
- BUILD TARGET הקפוא הנוכחי: `build/sos-rc-2026-09-13-ff426f46020fadafbd9d9a1c669b15dcb0007596` ב-SHA `ff426f46020fadafbd9d9a1c669b15dcb0007596`.
- זהו full-SHA immutable RC; artifact שייך תמיד ל-SHA הקפוא שנבנה בפועל, לא ל-HEAD עתידי של candidate.
- RC `02762ca2...` הוחלף לאחר Red-Team של model-level RED routing: calm one-tap setup כבר דחה מספר עמום, אך `AppConfig.contactsFor(RED)` עדיין יכול היה להחזיר איש קשר RED שמספרו אינו canonicalizable, ו-oneTap persisted ישן כזה יכול היה להישאר פעיל. ה-RC הנוכחי מוסיף `emergencyTargetReady`: RED list מסננת יעד לא-קנוני, `setOneTapContact` מסרב לשמור אותו, `oneTapContact()` מחזיר null עבור יעד ישן לא-כשיר, וטעינה/שמירה מנקה רק את oneTap id בלי למחוק את איש הקשר עצמו. `check_phone_target_canonicalization.py` מחייב את שכבת המודל הזאת.
- RC `1d24523a...` הוחלף כי למרות ש-extension/pause syntax כבר נכשלה-סגור בזמן dispatch, `OneTapSetupActivity` עדיין יכלה לשמור יעד one-press כזה ולהציג תחושת readiness שקרית. ה-RC הבא חייב canonicalize בזמן רגוע לפני `setOneTapContact()`, להסביר שאין להשתמש בשלוחה/השהיה, ולהחזיר לבחירת יעד בלי לשמור target לא-כשיר.
- RC `b4d63407...` הוחלף לאחר Red-Team של canonical phone parsing: normalization הישן הסיר כל non-digit, ולכן `+... x123`, pause/wait או syntax דומה עלולים היו לצרף ספרות של extension ל-endpoint. ה-RC הבא allowlists רק formatting רגיל (`0-9`, `+`, רווח, סוגריים, מקף, נקודה), מקבל `+` יחיד רק בתחילת המספר, ודוחה extension/pause/wait fail-closed לפני SOS.
- RC `dbbd00bb...` הוחלף לאחר הקשחת Windows P4 נוספת: `python`/`py` אינם מתקבלים רק כי הפקודה קיימת. ה-runner מריץ probe של `sys.version_info.major`, מקבל רק Python 3 אמיתי, משתמש ב-`py -3` רק לאחר probe מוצלח, ודוחה Windows Store alias/פקודה שבורה/non-Python3. `check_local_windows_p4.py` נועל זאת.
- RC `8ab50a38...` הוחלף לאחר Red-Team נוסף למסלול Windows המקומי: בחירת ה-RC הסתמכה על docs מקומיים שעלולים להיות stale, ו-`bash` מה-PATH יכול היה להיות WSL. המסלול עושה fresh fetch של `origin/candidate/sos-integrated-2026-09-12`, קורא את `EXECUTION_PRIORITY` ו-`SOS_RELEASE_TRUTH` מתוך fetched commit object באמצעות `git show` ללא checkout, ומקבל רק Git-for-Windows/MSYS עם `cygpath` ו-`MINGW/MSYS/CYGWIN`; WSL נדחה fail-closed. ה-static gate עודכן בהתאם.
- RC `66e05b9f...` הוחלף לאחר שנמצא שה-local Windows CI הישן בנה ישירות דרך Gradle/PowerShell ולכן עקף את ה-build entrypoint הקנוני ולא היה יכול להיחשב P4 evidence. המסלול החדש `SOS_BUILD_LOCAL_WINDOWS.cmd` → `tools/local_p4_windows.ps1` מאמת remote full-SHA RC, יוצר detached worktree זמני כדי לא להזיז פרויקט פתוח, משתמש ב-Android Studio SDK המקומי רק אם android-36 + Build Tools 36.0.0 קיימים, דורש Java 17, שומר candidate signing isolation, דורש `SOS_VERIFY_REPRODUCIBLE=1` + `SOS_REQUIRE_FROZEN_RC=1`, ומאציל רק ל-`bash ci/android_candidate_build.sh`. ה-shims ל-Windows זמניים ומחוץ ל-repo; אין קבלת Android SDK licenses אוטומטית; success/failure evidence נשמר ב-`%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT\<FULL_SHA>`. `check_local_windows_p4.py` כלול ב-preflight.
- RC `bded12e6...` הוחלף לאחר Red-Team של exact-target continuity אחרי direct SMS. לפני התיקון נבחר `canonicalPhone` נכון לפני duplicate-guard persistence וה-direct SMS/WhatsApp הראשוניים קיבלו אותו, אך callback state שמר את `SupportContact` המקורי. במקרה SMS failure או uncertain timeout, ה-UI המאוחר השתמש שוב ב-`contact.phone` הגולמי והפעיל canonicalization מחדש במקום לשמר את endpoint הבחירה המקורי. ה-RC הבא יצר snapshot של `SupportContact` שבו `phone=canonicalPhone` לפני `sendTextMessage`; failure/timeout WhatsApp, prepared SMS והחייגן מקבלים את אותו endpoint קפוא. `check_phone_target_canonicalization.py` מחייב snapshot זה ואוסר `directTarget = contact`.
- RC `54fbf2ed...` הוחלף לאחר שיפור runtime safety: `canonicalPhone` נגזר לפני duplicate-guard persistence; explicit resend עובר למסלול שמחייב fresh guard ללא clear מקדים; וכשל synchronous clear אחרי confirmed failure נשאר guarded ומדווח ככשל במקום `RETRY_ARMED`.
- RC `7a23c0b1...` הוחלף לאחר Red-Team של exact-target routing: direct SMS השתמש במספר השמור כפי שהוא, בעוד WhatsApp הפעיל normalization נפרד. `PhoneTargetCanonicalizer` הוסיף endpoint קנוני אחד: international חייב `+country...` או `00country...`; ישראלי מקומי 9–10 ספרות מומר ל-`+972`; bare ambiguous numbers ו-`+0...`/`00 0...` נכשלים-סגור ללא שליחה אוטומטית.
- RC `e8edab9c...` הוחלף לאחר שנוסף מסלול GitHub-hosted P4 frozen-RC-only עם `SOS_VERIFY_REPRODUCIBLE=1`, `SOS_REQUIRE_FROZEN_RC=1`, JDK17, actions מקובעים ל-commit SHA, canonical build ו-exact-SHA evidence. על RC הנוכחי `ff426f46...` run `34758981642`, job `103728271902`, הסתיים לפני runner עם `steps=null` ו-`logs=null`; זה INFRASTRUCTURE/QUOTA ולא code failure, ואין retry עיוור.
- RC `095ea869...` הוחלף לאחר Red-Team של failover usage/provenance: active providers יכלו לבנות moving candidate. כל ספק P4 פעיל חייב frozen-RC-only ו-`SOS_REQUIRE_FROZEN_RC=1`.
- RC `11b625c8...` הוחלף כי complete nonempty evidence לבדו לא הוכיח consistency עם bytes של APK/AAB. verification JSON, SHA256SUMS, build log ו-BUILD_STATUS חייבים exact source binding.
- RC `36110e5d...` הוחלף כי idempotent Codespaces publication לא חייב את כל סט הראיות הלא-ריק על artifact branch קיים.
- RC `30138b81...` הוחלף כי SmsSentReceiver דיווח retry-guard clear בלי לבדוק אם `SharedPreferences.commit()` הצליח.
- RC `08c1ccae...` נפסל בגלל duplicate-guard clock rollback risk.
- RC `33d9379...` הוחלף כי Codespaces publisher אפשר `BUILD_LOG.txt` אופציונלי.
- RC `99bf95d...` הוחלף כי image קודם לא הוכיח Build Tools 36.0.0 במפורש.
- ה-RC הנוכחי נועל image ציבורי immutable: `ghcr.io/redmadrobot/android/android-sdk:36-ndk-26.2.11394342-20260805@sha256:5ba2f1b929d3792784c451ccf05ad48bcd2662d05110ef557d693148e570c6f7`.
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
- RED routing ברמת המודל מחזירה רק targets שמספרם ניתן לקנוניזציה בטוחה. יעד עמום יכול להישאר כאיש קשר לעריכה, אבל אינו מופיע במסלול 🔴 ואינו נשמר/נשמר מחדש כ-one-tap.
- OneTap calm setup מריץ את אותו `PhoneTargetCanonicalizer` לפני persistence; יעד עם extension/pause/wait או מספר עמום אינו מסומן כ-active ומוחזר לבחירת יעד.
- לפני dispatch נבחר endpoint טלפון קנוני אחד. ה-canonicalizer דוחה extension/pause/wait במקום לצרף את ספרותיהם, מקבל `+` רק בתחילת המספר, ונכשל-סגור על syntax עמום.
- לפני direct SMS ה-endpoint הקנוני מוקפא ב-callback snapshot, ולכן גם SMS failure/timeout fallbacks משתמשים באותו endpoint בדיוק ולא גוזרים שוב יעד מה-contact הגולמי.
- אותה פעולה מנסה SMS ישיר ופותחת WhatsApp לאותו יעד עם אותה הודעה מוכנה.
- אין channel picker, target substitution או WhatsApp UI automation.
- callback SMS חד-פעמי; recreation/timeout אינם שולחים SMS נוסף.
- duplicate-dispatch guard חייב להישמר fail-closed; כשל persistence מבטל direct SMS באותו ניסיון ומשאיר רק ערוצים user-mediated מוכנים.
- clock rollback אינו נחשב expiry: guard נשאר פעיל. גם אם guard ישן עבר את חלון 45 השניות אבל `clear()` הסינכרוני נכשל, נשארים guarded ולא שולחים direct SMS נוסף אוטומטית.
- process-resilient SMS failure callback מנקה guard רק אם synchronous clear הצליח; evidence אינו רשאי לדווח clear success על כשל persistence.
- explicit resend אינו מוחק guard קודם; הוא עובר שוב דרך fresh synchronous guard persistence לפני direct SMS.
- שינויי המעגל הפרטי (`makePrimary`, `removeContact`, clear, target selection) transactional; כשל שמירה מחזיר את המצב הקודם וה-UI מודיע שהשינוי לא נשמר.
- SecureStore/Keystore fail-closed; no-SIM/permission/transport/WhatsApp failures נשארים על אותו יעד ומפעילים fallback בטוח.

## 3. P2–P3 — Home / Accessibility / Static gates

- Home ממוקד, רמזור מרכזי, ללא flashing/pulse/auto-animation.
- RTL, Dark Mode, TalkBack, large text/touch targets.
- Theme/Content/Store config-first; support contacts לא-מאומתים נשארים quarantine.
- שער יחיד לפני build: `python3 tools/preflight_all.py`.
- preflight כולל source/generated cleanliness, policy/store/privacy, SEND_SMS/Play, secure store, one-press, model-level RED readiness + calm-time canonical validation + canonical phone target binding + post-dispatch canonical snapshot + extension/pause fail-closed, duplicate-dispatch persistence, clock-rollback fail-closed, truthful SMS receiver evidence, transactional private-circle feedback, provider/signing isolation, full-SHA binding, frozen-RC-only P4 provider binding, guarded local Windows/Android Studio P4 delegation עם fresh remote truth + Git-Bash validation + verified Python3, one-click reproducible + complete + immutable Codespaces publication, mandatory published build log, complete nonempty + internally consistent evidence on idempotent publication, hosted frozen-RC workflow gate, reproducible active failovers, proven pinned Android toolchain image, exact Build Tools 36.0.0, mandatory 16KB zipalign, byte-level unsigned AAB proof, Python hashlib, canonical final-output selection, Buddy DEFER gate, Android 16 UI ו-Play readiness.
- `check_phone_target_canonicalization.py` מחייב model-level RED filtering, calm setup validation לפני persistence, extension/pause/wait rejection, endpoint קנוני אחד לפני duplicate guard, snapshot של אותו endpoint בתוך direct-SMS callback state, reuse דרך post-dispatch fallbacks, ואוסר `directTarget = contact` ו-raw `sendTextMessage(contact.phone)`.
- `check_failover_configs.py` מחייב את כל ספקי P4 הפעילים להיות frozen-RC-only בנוסף ל-exact checkout/reproducibility.
- `check_failover_reproducibility.py` מחייב reproducibility + frozen-RC mode באותה ריצה לכל ספק P4 פעיל.
- `check_local_windows_p4.py` מחייב local Windows P4 לבחור RC מ-fresh origin candidate, לקרוא את שני docs מתוך fetched commit, להשתמש ב-exact-RC detached worktree, לקבל רק Git-for-Windows/MSYS ולא WSL, לאמת Python3 אמיתי, לשמור signing isolation, Java17/Android36/BuildTools36, ללא auto-license acceptance, ולהאציל רק ל-build הקנוני.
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
- כל ספק/worker P4 פעיל חייב `SOS_REQUIRE_FROZEN_RC=1`; moving candidate אינו build target חוקי של מסלול P4.
- Lint PASS, package/version/minSdk/targetSdk/permissions/signature evidence.
- SHA-256 ל-APK+AAB.
- no unexpected native `.so`; 16KB zipalign evidence חובה.
- `ARTIFACT_VERIFICATION.json`: schemaVersion 3, `buildToolsVersion=36.0.0`, `zipalign16k=PASS`, `aabSignatureState=UNSIGNED_VERIFIED`, `playUploadReady=false`.
- publisher בוחר רק `LO_MEHAKIM_SOS_TEST_<SHORT_SHA>.apk` ו-`LO_MEHAKIM_SOS_UNSIGNED_TEST_<SHORT_SHA>.aab`; FIRST_BUILD אינו publish source.
- Local Windows/Android Studio worker: `SOS_BUILD_LOCAL_WINDOWS.cmd` הוא one-click wrapper בלבד; הוא אינו בונה מתוך Studio Shmidt ואינו דורש Node.js. הוא fresh-fetches את ה-candidate כדי לקרוא את ה-live RC, מאמת remote full-SHA RC, יוצר worktree מבודד של ה-full-SHA RC, reuses Android Studio SDK בלי לשנות את ה-SDK המקורי, מקבל רק Git Bash/MSYS ולא WSL, דורש executable Python 3 אמיתי, משתמש ב-shims זמניים לצורך התאמת Git Bash ל-Windows, מעביר exact ref/SHA ל-provider gate, מפעיל reproducibility, ומעתיק גם failure evidence אם build נכשל. אין auto-license acceptance ואין release signing secrets.
- Codespaces publisher חייב לסרב publication אם `build.log` חסר/ריק, ולפרסם אותו כ-`BUILD_LOG.txt`.
- אם immutable artifact branch לאותו SHA כבר קיים, idempotent PASS מותר רק אם כל evidence/artifact חובה קיים ולא-ריק, manifest/status קשורים ל-SHA הנכון, verification JSON ו-SHA256SUMS עקביים עם bytes של ה-APK/AAB, build log מכיל exact source PASS marker, reproducibility PASS וה-APK/AAB המרוחקים זהים byte-for-byte ל-build המקומי המאומת.
- Codespaces publication הוא לענף immutable `artifacts/sos-codespaces-<FULL_SOURCE_SHA>` ללא force-push.

Toolchain locked: AGP 8.11.1 + Gradle 8.13 + JDK 17 + compile/target 36 + Build Tools 36.0.0. Linux container paths משתמשים ב-image המוכח והקפוא לעיל. Android bootstrap נשאר fail-closed בלבד למקרה שרכיב באמת חסר ואינו מקבל רישיונות בשקט. `aapt2`/`apksigner`/`zipalign` exact; hashing ב-Python `hashlib`.

## 5. CI / Build failover

GitHub job עם `runner_id=0/NULL`, `steps=[]/null` וללא logs = INFRASTRUCTURE/RUNNER, לא CODE FAILURE.

סדר פעיל: Local Windows/Android Studio worker אם זמין → Codespaces → GitHub-hosted-if-capacity → CircleCI → Buildkite → Codemagic → Appcircle → Semaphore.
- Local Windows/Android Studio: zero-cost/private path; runnable רק כאשר יש גישה בפועל למכונת Windows. הוא אינו מאפשר ל-cloud automation לטעון שבוצעה בנייה מקומית בלי evidence מה-worker.
- Codespaces: frozen-RC-only, one-click reproducible, proven immutable toolchain image, immutable per-SHA artifact branch, mandatory build log publication, complete + internally consistent evidence verification גם במסלול idempotent של branch קיים.
- GitHub-hosted P4: frozen-RC-only, reproducible, pinned actions, canonical build; אם job נופל לפני steps/logs הוא Infrastructure/Quota ואסור retry עיוור.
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