# SOS — מקור אמת לשחרור

עודכן: 12.09.2026

מסמך זה הוא מקור האמת התפעולי לפרויקט „לא מחכים לקצה”. קוד וראיות Build קודמות לכל ניסוח במסמך.

## 1. מועמד הבנייה הפעיל

- מאגר: `michaels7482-commits/11`
- ענף פעיל: `candidate/sos-integrated-2026-09-12`
- בסיס Release Readiness אחרון: `759deb9b5c274284e6cdb5b2ced5712cec942289` (PR #4)
- המועמד המאוחד כולל:
  - תיקון Lint/API 26→27 של Release Readiness.
  - Release/Privacy/Store/Theme/Handoff.
  - ריבוי אנשים ללא תקרת 8.
  - fail-closed לכשל קריאת SecureStore/Keystore.
  - חסימת QuickHelp/one-tap כאשר הנתונים הפרטיים נעולים.
  - PWA multi-person + fail-closed.
  - canonical preflight הכולל 77/77, Theme, Store, Policy, Google Play future readiness, contact scaling ו-secure-store fail-closed.
  - מסלול Codespaces חינמי שמייצר Build/Lint/PWA evidence ו-APK כאשר סביבת Codespaces מופעלת.
  - כלל מוחלט: אין אשראי, אין paid trial, אין הפיכת המאגר לציבורי לצורך CI.

אין למזג ל-`main` ואין לקרוא למועמד Release עד evidence טרי במסלול שעובד בפועל.

## 2. הראיה ההיסטורית האחרונה לפני חסם GitHub Actions

על `33305fdaac7c100cceed3a5fde667fa74200766a`:
- `Build Android APK` עבר.
- `Android Emulator Smoke` עבר.
- 77/77 וכל שערי הבטיחות לפני Lint עברו.
- Android Lint עצר על שתי שגיאות `windowLightNavigationBar` עבור `minSdk=26`.

ב-`759deb9...` תוקנו רק קבצי styles כך שהמאפיין קיים ב-`values-v27` / `values-night-v27` בלבד. אחר כך GitHub-hosted Actions חדל להקצות runner בגלל quota, ולכן אין Build/Lint טרי של אותו HEAD.

## 3. סיווג חסם התשתית

`runner_id=0` / אפס Steps / no logs / no runner = `GITHUB INFRASTRUCTURE/QUOTA`, לא `CODE FAILURE`.

כלל קבוע:
1. לא לבצע retries עיוורים.
2. לא לתקן קוד בלי evidence שהקוד נכשל.
3. לעבור למסלול local/self-hosted/Codespaces חינמי.
4. להמשיך את כל העבודה שאינה תלויה ב-runner.

## 4. מועמד hardening המאוחד

השינויים המשמעותיים מעל `759deb9...`:
- `AppConfig.java` — ריבוי אנשי קשר, יעד one-tap מדויק בלבד, lock על כשל טעינה.
- `SecureStore.java` — clear סינכרוני עם הצלחה/כשל מפורשים.
- `MainActivity.java` — UI שמבדיל load-failure ממעגל ריק, איפוס מאובטח מפורש, Privacy view offline, רשימת אנשים scrollable.
- `QuickHelpActivity.java` — `PRIVATE_DATA_LOCKED` ⇒ לא שולח ולא בוחר יעד חלופי.
- `OneTapSetupActivity.java` — לא משנה יעד ולא מבקש SEND_SMS כאשר הנתונים נעולים.
- `web/app.js` — אין תקרת 8, אין auto-first-red, כשל decrypt ננעל fail-closed.
- `tools/check_contact_scaling.py` ו-`tools/check_secure_store_fail_closed.py` — Gates ייעודיים.

## 5. ניהול תוכן ומראה

מקורות הניהול:
- `org-config/content-he.json`
- `org-config/theme-he.json`
- `org-config/store-listing-he.json`

מנהל עתידי רשאי לשנות תוכן, מיתוג, צבעים, אייקונים ומיקרו-קופי במסגרת Gates.

Theme אינו רשאי לשנות אנשי קשר פרטיים, יעד SOS, ניתוב 🟢/🟡/🔴, SEND_SMS, fallback, הצפנה או מספרי חירום.

## 6. מסלול Build חלופי

`.devcontainer/devcontainer.json` מפעיל `.devcontainer/sos_build.sh`.

המסלול מבצע:
1. Environment/JDK/Android SDK check.
2. Gradle 8.13.
3. `tools/preflight_all.py`.
4. Android `assembleDebug`.
5. 16 KB fail-closed check.
6. Android `lintDebug`.
7. PWA smoke.
8. כתיבת `dist/codespace/status.txt`, `build.log`, `SHA256.txt`, APK ו-APK.b64.
9. commit/push של evidence חזרה לאותו ענף כדי שניתן יהיה לבדוק אותו בלי להעתיק לוגים ידנית.

## 7. תנאי Release מחייבים

Release ציבורי אסור עד:
1. Build טרי PASS על המועמד המאוחד.
2. canonical preflight PASS כולל 77/77 + contact-scaling + fail-closed + Privacy/Store/Theme/Policy.
3. Android Lint PASS.
4. Emulator/Smoke PASS על אותו source commit או artifact source commit מזוהה.
5. Samsung/Pixel אמיתי עם SIM פעיל, כולל SEND_SMS, permission denied, no service/failure, dual-SIM ו-restart/widget.
6. אין החלפת יעד שקטה.
7. אימות מחדש של מספרי הסיוע לפני הפצה.
8. התאמה בין Manifest, Privacy, Data Safety, Store Listing והצהרת SEND_SMS.
9. חתימת Release יציבה ו-SHA-256 של APK/AAB.

## כלל עליון

הוכחה לפני הכרזה. חסם של ספק אינו חסם של הפרויקט. אין להעביר למיכאל ניהול CI/Gradle/YAML/billing; אם פעולה פיזית שלו באמת בלתי נמנעת, מחזירים פעולה אחת בלבד.
