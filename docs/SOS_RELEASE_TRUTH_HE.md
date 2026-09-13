# SOS — מקור אמת לשחרור

עודכן: 13.09.2026

מסמך זה הוא מקור האמת התפעולי לפרויקט „לא מחכים לקצה”. קוד וראיות Build קודמות לכל ניסוח במסמך.

## 1. מקור אמת ומועמד Build

- מאגר פרטי: `michaels7482-commits/11`
- ענף פיתוח קנוני: `candidate/sos-integrated-2026-09-12`
- בכל ריצה מושכים HEAD טרי; אין SHA קבוע שמחליף את הענף הקנוני.
- BUILD TARGET הקפוא הנוכחי: `build/sos-rc-2026-09-13-99bf95d56a1a95f6c5ad82e30883a12221ed6084` ב-SHA `99bf95d56a1a95f6c5ad82e30883a12221ed6084`.
- זהו full-SHA immutable RC; artifact שייך תמיד ל-SHA הקפוא שנבנה בפועל, לא ל-HEAD עתידי של candidate.
- RC `bd9a08a...` הוחלף כ-Build Target כדי לאחד גם את CircleCI/Buildkite/GitLab/Codemagic/Appcircle/Semaphore לחוזה one-run reproducible. ה-runtime לא השתנה.
- RC `908b5a6b...` הוחלף כי Codespaces עוד היה fast-build כברירת מחדל וה-publisher בחר first-match artifacts.
- RC `6697ca89...` נפסל בגלל shared artifact branch + force-push race.
- RC `8adc447f...` נפסל בגלל evidence-publication gap.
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
- preflight כולל generated/source cleanliness, policy/store/privacy, SEND_SMS/Play, secure store, transactional private-circle UI feedback, one-press, duplicate-dispatch persistence, provider/signing isolation, full-SHA binding, one-click reproducible + complete + immutable Codespaces artifact publication, reproducible active failovers, pinned images, exact Build Tools 36.0.0, mandatory 16KB zipalign, byte-level unsigned AAB proof, Python hashlib, canonical final-output selection, Buddy DEFER gate, Android 16 UI ו-Play readiness.
- אין PASS ללא execution evidence על אותו SHA.

## 4. P4 — Build truth

פקודת build יחידה: `bash ci/android_candidate_build.sh`.

חובה להפיק על אותו SHA:
- reproducible APK + AAB אמיתיים ולא ריקים.
- `SOURCE_COMMIT.txt`, `status.txt` עם PASS ו-build log.
- `REPRODUCIBILITY_PASS=1` באותו provider run.
- Lint PASS, package/version/minSdk/targetSdk/permissions/signature evidence.
- SHA-256 ל-APK+AAB.
- no unexpected native `.so`; 16KB zipalign evidence חובה.
- `ARTIFACT_VERIFICATION.json`: schemaVersion 3, `buildToolsVersion=36.0.0`, `zipalign16k=PASS`, `aabSignatureState=UNSIGNED_VERIFIED`, `playUploadReady=false`.
- publisher בוחר רק את שמות ה-output הסופיים הקנוניים לפי SHORT_SHA; FIRST_BUILD אינו publish source.
- Codespaces publication הוא לענף immutable `artifacts/sos-codespaces-<FULL_SOURCE_SHA>` ללא force-push.

Toolchain locked: AGP 8.11.1 + Gradle 8.13 + JDK 17 + compile/target 36 + Build Tools 36.0.0 + Android command-line tools rev 15859902. `aapt2`/`apksigner`/`zipalign` exact; hashing ב-Python `hashlib`.

## 5. CI / Build failover

GitHub job עם `runner_id=0/NULL`, `steps=[]/null` וללא logs = INFRASTRUCTURE/RUNNER, לא CODE FAILURE.

סדר פעיל: Codespaces → CircleCI → Buildkite → GitLab → Codemagic → Appcircle → Semaphore.
- Codespaces: one-click reproducible, immutable image, immutable per-SHA artifact branch.
- CircleCI/Buildkite/GitLab/Codemagic/Appcircle/Semaphore: כולם דורשים `SOS_VERIFY_REPRODUCIBLE=1` באותה ריצה דרך canonical script.
- CircleCI Free: private/no-card לפי התיעוד העדכני; config repo קיים.
- Buildkite Free: no-card; config repo קיים.
- GitLab Free: compute quota מוגבל אך קיים; config repo קיים.
- Codemagic individual: free macOS M2 minutes; missing exact SDK/Build Tools → fail closed.
- Buddy = DEFER עד שיוכח immutable image binding.
- Floot native אינו canonical; Hugging Face Jobs rejected pay-as-you-go; Replit rejected while subscription-required.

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

הוכחה לפני הכרזה. חסם של ספק אינו חסם של הפרויקט. אין להעביר למיכאל ניהול CI/Gradle/YAML/billing. אם פעולה פיזית באמת בלתי-נמנעת, מחזירים פעולה אחת בלבד.
