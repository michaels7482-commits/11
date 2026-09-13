# SOS — מקור אמת לשחרור

עודכן: 13.09.2026

מסמך זה הוא מקור האמת התפעולי לפרויקט „לא מחכים לקצה”. קוד וראיות Build קודמות לכל ניסוח במסמך.

## 1. מקור אמת ומועמד Build

- מאגר פרטי: `michaels7482-commits/11`
- ענף פיתוח קנוני: `candidate/sos-integrated-2026-09-12`
- בכל ריצה מושכים HEAD טרי; אין SHA קבוע שמחליף את הענף הקנוני.
- BUILD TARGET הקפוא הנוכחי: `build/sos-rc-2026-09-13-908b5a6b4d5be96d9c1197b4594771e87d38e2cd` ב-SHA `908b5a6b4d5be96d9c1197b4594771e87d38e2cd`.
- זהו full-SHA immutable RC; artifact שייך תמיד ל-SHA הקפוא שנבנה בפועל, לא ל-HEAD עתידי של candidate.
- RC `6697ca89...` נפסל כ-Build Target מפני שהשתמש בענף artifact משותף עם force-push, ולכן Codespace ישן היה יכול לדרוס ראיות של SHA חדש. ה-RC הנוכחי מפרסם לענף immutable ייחודי `artifacts/sos-codespaces-<FULL_SHA>` וללא force-push.
- RC `8adc447f...` נפסל כ-Build Target מפני שמסלול הפרסום של Codespaces לא שימר את מלוא חבילת הראיות המובנית ולא אימת אותה מחדש לפני push. ה-runtime עצמו לא נפסל.
- RC `931b2d5...` נפסל כי כשל persistence ב-`makePrimary`/`removeContact` יכול היה להיסגר ב-UI בלי הודעת כשל מפורשת, ולכן המשתמש עלול היה לחשוב ששינוי במעגל הפרטי נשמר למרות rollback תקין.
- RC `95532d0...` נפסל כי Candidate AAB סומן `UNSIGNED_STRUCTURAL_TEST` בלי הוכחה מתוך bytes שאין JAR signature entries.
- RC `342bb692...` נפסל מפני שה-shared artifact verifier עדיין יכול היה להשתמש ב-highest-installed Android Build Tools וב-zipalign אופציונלי.
- RC `a88ab6b...` נפסל מפני ש-16KB `zipalign` evidence היה best-effort.
- RC `7e7295b...` נפסל בגלל floating highest-installed Android verification tools.
- RC `6fa04e9...` נפסל בגלל mutable Codespaces image.
- RC קפוא אינו זז. סיכון מוצר/אבטחה/פרובננס מהותי פוסל RC; מתקנים candidate ורק אז יוצרים RC חדש.

## 2. P1 — one-press safety truth

- לחיצה 🔴 מתוך Home הפנימי → `QuickHelpActivity`.
- home-screen widget → `QuickHelpActivity` ישירות באמצעות app-created `PendingIntent`; זה fast path one-press מאושר.
- Android static shortcut אינו מפעיל SOS ישירות: הוא פותח `LauncherActivity` אינרטית → `HomeActivity`, ואז נדרשת לחיצה 🔴.
- `HomeActivity`, `QuickHelpActivity`, `MainActivity` ו-`SmsSentReceiver` הם `exported=false`.
- יעד RED פרטי מדויק נבחר מראש בזמן רגוע.
- אותה פעולה מנסה SMS ישיר ופותחת WhatsApp לאותו יעד עם אותה הודעה מוכנה.
- אין channel picker, target substitution או WhatsApp UI automation.
- callback SMS חד-פעמי; recreation/timeout אינם שולחים SMS נוסף.
- duplicate-dispatch guard חייב להישמר fail-closed; כשל persistence מבטל direct SMS באותו ניסיון ומשאיר רק ערוצים user-mediated מוכנים.
- שינויי המעגל הפרטי (`makePrimary`, `removeContact`, clear, target selection) חייבים להישמר transactionally; כשל שמירה מחזיר את המצב הקודם וה-UI חייב להודיע שהשינוי לא נשמר.
- SecureStore/Keystore fail-closed; no-SIM/permission/transport/WhatsApp failures נשארים על אותו יעד ומפעילים fallback בטוח.

## 3. P2–P3 — Home / Accessibility / Static gates

- Home ממוקד, רמזור מרכזי, ללא flashing/pulse/auto-animation.
- RTL, Dark Mode, TalkBack, large text/touch targets.
- Theme/Content/Store config-first; support contacts לא-מאומתים נשארים quarantine.
- שער יחיד לפני build: `python3 tools/preflight_all.py`.
- preflight כולל generated/source cleanliness, org/theme, support, store/privacy/policy, SEND_SMS/Play, secure store, one-press, recent-dispatch guard persistence, failover configs, full-SHA binding, complete+immutable Codespaces artifact contract, signing isolation, pinned Codespaces image, exact Build Tools verification גם ב-build וגם ב-shared artifact verifier, mandatory 16KB zipalign, verified-unsigned candidate AAB, Buddy fail-closed defer, 77 gate, Android 16 UI ו-Play readiness.
- אין PASS ללא execution evidence על אותו SHA.

## 4. P4 — Build truth

פקודת build יחידה: `bash ci/android_candidate_build.sh`.

חובה להפיק על אותו SHA:
- APK + AAB אמיתיים ולא ריקים.
- `SOURCE_COMMIT.txt`, `status.txt` עם PASS ו-build log.
- Lint PASS, package/version/minSdk/targetSdk/permissions/signature evidence.
- SHA-256 ל-APK+AAB.
- no unexpected native `.so`; 16KB zipalign evidence הוא חובה ולא best-effort.
- `ARTIFACT_VERIFICATION.json` חייב להיות schemaVersion 3, `buildToolsVersion=36.0.0`, `zipalign16k=PASS`, `aabSignatureState=UNSIGNED_VERIFIED`.
- Candidate AAB נפסל אם נמצאים JAR signature entries תחת `META-INF` (`.SF/.RSA/.DSA/.EC`).
- artifact publication חייב לשמר את מלוא הראיות ולבצע revalidation של schema/build-tools/16KB/AAB signature/hashes לפני push.
- publication הוא לענף immutable ייחודי `artifacts/sos-codespaces-<FULL_SOURCE_SHA>`; אין force-push ואין alias משותף שניתן לדריסה.
- לאחר artifact ראשון אמיתי: `SOS_VERIFY_REPRODUCIBLE=1`.

Toolchain locked: AGP 8.11.1 + Gradle 8.13 + JDK 17 + compile/target 36 + Build Tools 36.0.0 + Android command-line tools rev 15859902. `aapt2`/`apksigner`/`zipalign` נלקחים בדיוק מ-`build-tools/36.0.0` הן ב-build והן ב-shared verifier; חסרון של אחד מהם חוסם PASS. אין PATH/highest-installed fallback. Candidate hashing ו-published-artifact hashing משתמשים ב-Python `hashlib`.

## 5. CI / Build failover

GitHub job עם `runner_id=0/NULL`, `steps=[]/null` וללא logs = INFRASTRUCTURE/RUNNER, לא CODE FAILURE; אין retries עיוורים.

Codespaces:
- build רק מ-frozen approved snapshot; המסלול הקנוני משתמש בשם branch שמכיל את כל 40 תווי ה-SHA.
- image נעול ל-`saschpe/android-sdk@sha256:316f22cf82e99c5b9aff0cfd2d7d8a50105943c6a1bb208f237108174de48754`.
- `.devcontainer/sos_build.sh` קורא ל-build הקנוני בלבד ואחרי PASS רשאי לפרסם רק לענף `artifacts/sos-codespaces-<FULL_SOURCE_SHA>`.
- publisher חייב לשמר ולבדוק מחדש `ARTIFACT_VERIFICATION.json`, APK badging/signature, metadata, native-libs gate, 16KB evidence, reproducibility evidence, source SHA, build status ו-SHA256.
- stale worker אינו רשאי לדרוס artifact אחר; force-push אסור.
- artifact branch מתקבל רק עם `result=PASS`, exact `SOURCE_COMMIT`, schema 3 ו-SHA256 תקינים.

Failover פעיל: Codespaces → CircleCI → Buildkite → GitLab → Codemagic → Appcircle → Semaphore.
- Codemagic free individual משתמש ב-macOS M2; candidate build cross-platform אינו דורש GNU coreutils. אם Android SDK 36/Build Tools 36.0.0 המלאים אינם זמינים בתמונת macOS, ה-build נכשל fail-closed.
- Buddy = **DEFER**: בסכימת BUILD שנבדקה לא הוכחה נעילת immutable Docker digest. `buddy.yml` מבצע `exit 89` לפני checkout/build, ו-`tools/check_buddy_provider_deferred.py` נועל זאת ב-preflight. לאחר Buddy עוברים לספק אחר מתאים.
- Floot native אינו canonical; Floot VM HOLD. Hugging Face Jobs rejected pay-as-you-go; Replit rejected while subscription-required.

Candidate AAB הוא `UNSIGNED_TEST` ואינו Play upload candidate.

## 6. Signed Release / Google Play

- signed release רק דרך `ci/android_signed_release.sh` וה-workflow המוגן.
- release secrets אינם זמינים ל-candidate/failover builders.
- APK/AAB certificate SHA256 חייב להתאים ל-release keystore.
- כלי האימות נעולים ל-Build Tools 36.0.0; zipalign 16KB evidence חובה.
- applicationId: `app.lomehakim.sos`; compile/target SDK 36.
- `SEND_SMS` רק תחת use case `Physical safety/emergency alerts to send SMS` ובהתאמה מלאה ל-behavior/disclosure/Store/Privacy/Data Safety/Permissions Declaration.
- אם Play דוחה: אין עקיפה; prepared-SMS Play-safe fallback.

## 7. Runtime / physical acceptance

אין release ציבורי לפני evidence על מכשיר Android אמיתי: Launcher→Home, Home RED→QuickHelp, widget one-press, static shortcut safety, SEND_SMS allow/deny, single/dual/no-default SIM, SMS success/failure/timeout, WhatsApp standard/business/absent, reboot/widget persistence, RTL/Dark/130%/TalkBack. Emulator אינו תחליף ל-SIM/carrier acceptance.

## 8. ניהול ומסירה

מקורות ניהול: `org-config/content-he.json`, `org-config/theme-he.json`, `org-config/store-listing-he.json`, `org-config/EDIT_ME_FIRST_HE.md`, `APPLY_BASIC_CHANGES.cmd`, `python tools/apply_operator_config.py`. Theme/content אינם רשאים לשנות יעד SOS, routing בטיחותי, SEND_SMS, fallback, הצפנה או SecureStore.

## כלל עליון

הוכחה לפני הכרזה. חסם של ספק אינו חסם של הפרויקט. אין להעביר למיכאל ניהול CI/Gradle/YAML/billing. אם פעולה פיזית באמת בלתי-נמנעת, מחזירים פעולה אחת בלבד.
