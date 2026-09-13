# SOS — סדר ביצוע קנוני עד מוצר Android מקצועי

עודכן: 13.09.2026

המטרה: להגיע מהר ככל האפשר ל-Android APK/AAB מקצועיים, בלי להקריב בטיחות, נגישות, פרטיות או יכולת תחזוקה עתידית. המסמך קובע סדר עבודה; הוא אינו רשימת רעיונות.

## P0 — SOURCE OF TRUTH / RECONCILIATION
**חובה לפני כל סבב.**
- repo פרטי: `michaels7482-commits/11`
- branch פעיל: `candidate/sos-integrated-2026-09-12`
- BUILD TARGET קפוא נוכחי: `build/sos-rc-2026-09-13-fed2adf` / `fed2adfcad75fee71b1cc75a69ecabc574d9bb84`.
- למשוך HEAD טרי לפני שינוי/בדיקה/build.
- לוודא שאין פיצול היסטוריה או שינוי אוטומטי שלא נכנס ל-HEAD.
- כל ראיית build/QA חייבת לשאת exact SHA.
- לפני build חיצוני מותר ליצור branch snapshot קפוא מ-SHA מאושר, כדי למנוע HEAD drift בזמן שה-candidate ממשיך להתפתח.
- אין להזיז RC קפוא. אם נמצא סיכון מוצר/אבטחה/פרובננס מהותי — פוסלים אותו, מתקנים candidate ורק אז יוצרים RC חדש.
- RC `7e7295b...` נפסל משום שכלי אימות ה-artifact נבחרו כגרסה הגבוהה ביותר שהותקנה במקום Build Tools 36.0.0 המדויק.

## P1 — ליבת הצלה / one-press
**העדיפות הגבוהה ביותר במוצר.**
- 🔴 מתוך Home + widget מתכנסים ישירות ל-`QuickHelpActivity`.
- ה-widget הוא fast path one-press אמיתי דרך `PendingIntent` שנוצר בידי האפליקציה.
- Android static shortcut **אינו** רשאי להפעיל RED/SOS אוטומטית: הוא פותח רק `LauncherActivity` אינרטית → `HomeActivity`, ואז המשתמש לוחץ 🔴.
- `LauncherActivity` היא boundary מיוצאת מינימלית בלבד; `HomeActivity`, `QuickHelpActivity`, `MainActivity` ו-`SmsSentReceiver` נשארים `exported=false`.
- יעד RED פרטי אחד נבחר מראש בזמן רגוע.
- לחיצה אחת מתוך Home/Widget: ניסיון SMS ישיר + פתיחת WhatsApp לאותו אדם עם אותה הודעה מוכנה.
- אין מסך בחירת ערוץ במסלול החירום.
- אין החלפת נמען אוטומטית.
- SecureStore/fail-closed: אם המידע הפרטי לא נקרא, אין infer/overwrite/send.
- כשל SMS / no-SIM / dual-SIM / permission denied / timeout / WhatsApp missing חייבים fallback ברור בלי יעד חדש.

**Exit:** `check_one_press_contract.py`, secure-store/contact gates עוברים על אותו HEAD.

## P2 — Home, רמזור, צ'קלקה ונגישות
- Home מינימלי: המוצר + משפט קצר + רמזור מרכזי + פעולה משנית אחת.
- גוף רמזור כהה; 3 נורות עגולות גדולות; צ'קלקת SOS אדום/כחול סטטית.
- ללא הבהוב/pulse/animation אוטומטית.
- RTL, Dark Mode, TalkBack/content descriptions, 130% font, touch targets גדולים.
- "מיועד לטובת כולם • ללא פרסומות וללא מעקב".
- עזרת עמיתים לפני קווי מערכת במסך המשני; שום שירות חיצוני אינו יעד אוטומטי של הרמזור.
- Theme חייב להיות config-first דרך `org-config/theme-he.json` + `apply_theme_config.py`.

**Exit:** theme + focused-home + org-sync gates עוברים.

## P3 — Product/Policy static gates
- `python3 tools/preflight_all.py` הוא שער יחיד לפני build.
- כולל: org-config, theme, support verification, store listing, policy consistency, operator editability, secure store, one-press, clean source tree, failover/provider config, candidate signing isolation, pinned Codespaces image, exact Build Tools 36.0.0 verification, 77 gate, Android 16 UI, Google Play readiness.
- pending/unverified support contacts נשארים quarantine.

**Exit:** PREFLIGHT PASS על exact HEAD.

## P4 — Build current HEAD / frozen approved snapshot: APK + AAB
**לא לעצור בגלל ספק יחיד.**
- פקודת build אחידה: `bash ci/android_candidate_build.sh`.
- סדר failover: Codespaces → CircleCI → Buildkite → GitLab → Codemagic → Appcircle → Semaphore → Buddy → builder חינמי אחר שעומד בכללים.
- Codespaces חייב להשתמש ב-image immutable: `saschpe/android-sdk@sha256:316f22cf82e99c5b9aff0cfd2d7d8a50105943c6a1bb208f237108174de48754`; ה-preflight חייב להכשיל regression חזרה ל-tag משתנה.
- build ואימות ה-artifacts חייבים להשתמש ב-Build Tools `36.0.0` בדיוק; `aapt2`, `apksigner` ו-`zipalign` אינם נבחרים לפי "highest installed".
- Floot native project אינו מקור ה-Android הקנוני ולכן אין לבזבז עליו native-build quota; Floot VM HOLD.
- אין כרטיס, paid trial, pay-as-you-go, public repo או החלשת פרטיות.
- GitHub hosted/self-hosted job עם `runner_id=0/NULL`, `steps=[]/null` וללא logs = INFRASTRUCTURE/RUNNER, לא CODE FAILURE.
- Candidate build ראשון במצב מהיר.
- לאחר APK ראשון אמיתי: להריץ שוב עם `SOS_VERIFY_REPRODUCIBLE=1` כדי להשוות שני clean builds.
- 16KB zip alignment נבדק; `.so` חדש מחייב gate מפורש.

**Exit:** APK + AAB לא ריקים, SHA256, SOURCE_COMMIT=SHA שנבנה בפועל, status PASS, build log.

## P5 — Emulator / runtime smoke
- launch דרך `LauncherActivity` ולוודא מעבר ל-Home.
- RTL/Dark/130%/TalkBack בסיסי.
- לחיצה 🔴 בתוך Home → `QuickHelpActivity`.
- widget → `QuickHelpActivity` ישירות דרך app-created PendingIntent.
- static shortcut → `LauncherActivity`/Home בלבד; אסור שיפעיל SMS/QuickHelp ללא לחיצת 🔴 נוספת.
- permission denied/no SMS handler/WhatsApp missing fallbacks.
- אין טענה על SIM/carrier מתוך emulator.

**Exit:** smoke evidence על אותו SHA.

## P6 — Android real-device / SIM acceptance
**חובה לפני public release.**
- מכשיר Android אמיתי.
- SIM יחיד + dual-SIM + no-default SMS subscription.
- SEND_SMS permission allow/deny.
- SMS success/failure/timeout.
- WhatsApp standard / Business / absent.
- widget אחרי reboot.
- static shortcut safety + Home launch.
- Android 15/16 ככל שנגיש.
- אין claim של PASS לפני בדיקה פיזית.

**Exit:** physical acceptance evidence.

## P7 — Google Play release truth
- applicationId יציב `app.lomehakim.sos`.
- compile/target SDK 36.
- `SEND_SMS` רק תחת use case `Physical safety/emergency alerts to send SMS` ובהתאמה מלאה בין core functionality, prominent disclosure, Store Listing, Privacy ו-Permissions Declaration.
- release signing / Play App Signing.
- signed AAB בלבד להעלאה.
- Data Safety, privacy, versionCode/versionName, screenshots/listing.
- אם Play דוחה SEND_SMS exception: לא לעקוף; להכין Play-safe fallback עם prepared SMS while direct APK keeps approved direct behavior only if distribution/legal route permits.

**Exit:** signed, policy-consistent AAB ready for Play upload.

## P8 — מסירה, תחזוקה והפצה
- `org-config/EDIT_ME_FIRST_HE.md` למנהל הבא.
- `APPLY_BASIC_CHANGES.cmd` / `python tools/apply_operator_config.py`.
- שינויי טקסט/צבע/מיתוג/פרטי הפצה בלי Java.
- safety-critical routing/permissions/storage אינם editable דרך Theme.
- deployment contact יכול להיות none/phone/whatsapp/email/url ולא hard-coded למיכאל.
- repo נשאר private; גוף עתידי מקבל הרשאות מבוקרות.

## מחקר מתמשך — מותר במקביל, לא במקום ביצוע
בזמן שחסם תשתיתי מונע P4, ממשיכים רק במחקר שמקצר מסלול קיים: builders חינמיים, Google Play policy, Android compatibility, reproducibility, accessibility/testing. כל ממצא שימושי חייב להסתיים ב-APPLY/REJECT/DEFER מתועד.

## Shared engineering bridge עם Studio Shmidt
מותר להעביר דו-כיוונית רק מנגנונים כלליים: CI/failover, build evidence, reproducibility, 16KB, artifact hashing, privacy/release gates, operator handoff patterns. אסור להעביר אוטומטית UX, product copy, אנשי קשר, policies ספציפיים, קבצי משתמש או דרישות מוצר.

## Stop rule
אין להוסיף פיצ'ר צדדי חדש לפני שיש current-head או frozen-approved-snapshot APK/AAB, אלא אם הוא פותר blocker של P1-P4 או סיכון release מהותי.
