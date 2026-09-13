# SOS רמזור — WORK HANDOFF

עודכן: 13.09.2026

## מטרה
להוציא APK/AAB אמיתיים ומאומתים של אפליקציית Android „לא מחכים לקצה”, בלי להפוך את מיכאל למנהל טכני, בלי כרטיס אשראי, בלי repo ציבורי ובלי להכריז PASS ללא ראיה.

## מקור אמת
- Repo פרטי: `michaels7482-commits/11`
- Candidate: `candidate/sos-integrated-2026-09-12`
- בתחילת כל סבב חובה למשוך HEAD טרי ולקרוא:
  - `docs/EXECUTION_PRIORITY.md`
  - `docs/SOS_RELEASE_TRUTH_HE.md`
- מהם בלבד נגזר ה-BUILD TARGET/RC הקפוא החי. אין להעדיף SHA ישן מהשיחה.

## BUILD TARGET בזמן יצירת המסמך
- Branch: `build/sos-rc-2026-09-13-a88ab6b`
- SHA: `a88ab6b51f1e6c6bb11431eb0d34d2357156d8a8`

## מצב מאומת
- ה-RC קיים וקפוא.
- candidate שמעליו שינה רק מסמכי מקור אמת, לא קוד אפליקציה.
- GitHub self-hosted run על `a88ab6b` בוטל לפני הקצאת runner: `steps=null`, `logs=null`; זה INFRASTRUCTURE/RUNNER ולא CODE FAILURE.
- אין עדיין `artifacts/sos-codespaces`.
- אין external status של CircleCI על RC זה; אין להניח שהוא מחובר.
- אין להכריז APK/AAB מוכנים עד שיש artifact אמיתי על exact SOURCE_COMMIT.

## מסלול ראשון ב-WORK — Codespaces
פתח:
`https://codespaces.new/michaels7482-commits/11/tree/build/sos-rc-2026-09-13-a88ab6b?quickstart=1`

אם מופיע Create codespace ללא דרישת כרטיס/תשלום:
1. לחץ Create codespace.
2. אל תשנה machine, branch או devcontainer.
3. אל תוסיף כרטיס אשראי.
4. אל תהפוך repo לציבורי.
5. אל תעבור ל-paid trial/pay-as-you-go.
6. אם נדרשת הסכמה כספית/כרטיס/שדרוג — עצור את המסלול הזה ועבור ל-failover ללא תשלום.

`.devcontainer/devcontainer.json` משתמש ב-image immutable:
`saschpe/android-sdk@sha256:316f22cf82e99c5b9aff0cfd2d7d8a50105943c6a1bb208f237108174de48754`

ה-`postCreateCommand` מפעיל:
`bash .devcontainer/sos_build.sh`

והוא מפעיל את builder הקנוני:
`bash ci/android_candidate_build.sh`

אחרי PASS מותר לפרסם evidence רק ל-`artifacts/sos-codespaces`. אין לשנות candidate מתוך build.

## Contract של PASS
לא לקבל „נבנה” בלי כל אלה:
- status/BUILD_STATUS = PASS
- `SOURCE_COMMIT.txt` שווה בדיוק ל-RC שנבנה
- APK אמיתי ולא ריק
- AAB אמיתי ולא ריק
- SHA256 לשניהם
- package `app.lomehakim.sos`
- versionCode `10000`
- versionName `1.0.0`
- minSdk `26`
- targetSdk `36`
- SEND_SMS בהתאם ל-contract
- אין READ_SMS / RECEIVE_SMS / READ_CONTACTS / INTERNET / location / microphone / CALL_PHONE
- `aapt2` / `apksigner` / `zipalign` מתוך `build-tools/36.0.0` בדיוק
- 16 KB zip alignment PASS
- no unexpected native `.so`
- Android lint PASS

## אחרי artifact ראשון
הרץ build שני נקי עם `SOS_VERIFY_REPRODUCIBLE=1`. אין לעבור ל-P5 claim לפני reproducibility evidence.

## P5
אחרי שני builds תקינים:
- Launcher → Home
- RTL
- Dark Mode
- 130% text
- TalkBack בסיסי
- RED מתוך Home → QuickHelp
- widget → QuickHelp
- static shortcut → Launcher/Home בלבד
- permission denied fallback
- no SMS handler fallback
- WhatsApp missing fallback

## P6
לפני public release חובה Android אמיתי + SIM matrix:
- single SIM
- dual SIM
- no default SMS subscription
- SEND_SMS allow/deny
- SMS success/failure/timeout
- WhatsApp standard/business/absent
- widget after reboot

אין לטעון P6 PASS מתוך emulator.

## ONE-PRESS SAFETY — אסור לשנות
- exact private RED target שנבחר מראש
- direct SMS attempt + prepared WhatsApp לאותו יעד ולאותה הודעה
- אין picker בזמן חירום
- אין target substitution
- אין WhatsApp UI automation
- `HomeActivity` / `QuickHelpActivity` / `MainActivity` / `SmsSentReceiver` הם `exported=false`
- `LauncherActivity` היא exported boundary אינרטית בלבד
- static shortcut אינו מפעיל SOS ישירות
- SecureStore fail-closed
- recreation/process death אינם גורמים SMS כפול
- confirmed SMS failure יכול לנקות רק retry guard לא-רגיש; לעולם לא auto-retry

## Failover אם Codespaces חסום
1. CircleCI
2. Buildkite
3. GitLab
4. Codemagic
5. Appcircle
6. Semaphore
7. Buddy רק אם provider gate הקנוני מתיר
8. ספק חינמי/private/no-card אחר שעומד ב-contract

כל ספק חייב private repo + exact RC/SHA checkout + `ci/android_candidate_build.sh` + ללא החלשת gates + ללא secrets ל-candidate + ללא תשלום + ללא public repo.

## NO-STANDBY
אם ספק חסום — עבור מיד לספק הבא או בצע עבודה ממשית שמקדמת APK/Release. אין לסיים רק ב„מחכה”.

## Google Play
- signed release נפרד מ-candidate.
- signed release רק דרך `ci/android_signed_release.sh` + protected `production-release` environment.
- candidate AAB הוא `UNSIGNED_TEST` בלבד.
- SEND_SMS רק use case הרשמי `Physical safety/emergency alerts to send SMS`.
- אם Play דוחה — אין עקיפה; prepared-SMS Play-safe fallback.

## מה לדווח למיכאל
רק:
- APK/AAB אמיתיים + PASS
- FAIL אמיתי עם root cause
- תיקון משמעותי שיושם
- provider transition שבוצע
- release decision
- פעולה אחת שבאמת רק מיכאל יכול לבצע

אין לבקש ממנו לבחור branch/tool/Gradle/CI/YAML.
