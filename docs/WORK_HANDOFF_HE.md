# SOS רמזור — WORK HANDOFF

עודכן: 13.09.2026

## מטרה
להוציא APK/AAB אמיתיים ומאומתים של אפליקציית Android „לא מחכים לקצה”, בלי להפוך את מיכאל למנהל הטכני, בלי כרטיס אשראי, בלי repo ציבורי ובלי להכריז PASS ללא ראיה.

## מקור אמת
- Repo פרטי: `michaels7482-commits/11`
- Candidate: `candidate/sos-integrated-2026-09-12`
- בתחילת כל סבב חובה למשוך HEAD טרי ולקרוא:
  - `docs/EXECUTION_PRIORITY.md`
  - `docs/SOS_RELEASE_TRUTH_HE.md`
  - `docs/CODESPACES_ONE_CLICK_HE.md`
- מהם בלבד נגזר ה-BUILD TARGET/RC הקפוא החי. אין להעדיף SHA ישן מהשיחה או מהמסמך הזה.

## BUILD TARGET בזמן עדכון המסמך
- Branch: `build/sos-rc-2026-09-13-08c1ccae072fd87ff449e0d1518439f19fd2822d`
- SHA: `08c1ccae072fd87ff449e0d1518439f19fd2822d`

אם Release Truth עבר ל-RC חדש יותר — החדש גובר אוטומטית.

## מצב מאומת
- ה-RC הנוכחי הוא full-SHA immutable.
- אין עדיין artifact מאומת על ה-RC הזה.
- GitHub hosted/self-hosted run ללא runner/steps/logs הוא INFRASTRUCTURE/RUNNER ולא CODE FAILURE.
- אין להכריז APK/AAB מוכנים עד שיש artifact אמיתי עם `SOURCE_COMMIT` זהה ל-BUILD TARGET החי.

## מסלול ראשון ב-WORK — Codespaces
השתמש בקישור החי שב-`docs/CODESPACES_ONE_CLICK_HE.md`. בזמן עדכון מסמך זה:

`https://codespaces.new/michaels7482-commits/11/tree/build/sos-rc-2026-09-13-08c1ccae072fd87ff449e0d1518439f19fd2822d?quickstart=1`

אם מופיע Create codespace ללא דרישת כרטיס/תשלום:
1. לחץ Create codespace.
2. אל תשנה machine, branch או devcontainer.
3. אל תוסיף כרטיס אשראי.
4. אל תהפוך repo לציבורי.
5. אל תעבור ל-paid trial/pay-as-you-go.
6. אם נדרשת הסכמה כספית/כרטיס/שדרוג — עצור את המסלול הזה ועבור מיד ל-failover ללא תשלום.

`.devcontainer/devcontainer.json` משתמש ב-image immutable pinned by digest. `postCreateCommand` מפעיל `bash .devcontainer/sos_build.sh`, והוא מפעיל רק את `bash ci/android_candidate_build.sh` הקנוני.

Codespaces דורש `SOS_VERIFY_REPRODUCIBLE=1` באותה ריצה. אחרי PASS מותר לפרסם evidence רק לענף immutable פר-SHA:
`artifacts/sos-codespaces-<FULL_SOURCE_SHA>`.

אין force-push ואין שינוי של candidate מתוך build.

## Contract של PASS
לא לקבל „נבנה” בלי כל אלה:
- `status.txt` / BUILD_STATUS = PASS
- `SOURCE_COMMIT.txt` = exact RC שנבנה
- APK אמיתי ולא ריק
- AAB אמיתי ולא ריק
- `REPRODUCIBILITY_PASS=1`
- `BUILD_LOG.txt` קיים ולא-ריק ומקורו ב-`build.log`; publisher מסרב publication אם הוא חסר
- SHA256 לשניהם
- package `app.lomehakim.sos`
- versionCode `10000`
- versionName `1.0.0`
- minSdk `26`
- targetSdk `36`
- exact Build Tools `36.0.0`; `aapt2` / `apksigner` / `zipalign` חובה
- 16 KB zip alignment PASS; אין best-effort
- `ARTIFACT_VERIFICATION.json` schemaVersion 3, `buildToolsVersion=36.0.0`, `zipalign16k=PASS`, `aabSignatureState=UNSIGNED_VERIFIED`, `playUploadReady=false`
- Candidate AAB ללא JAR signature entries תחת `META-INF` (`.SF/.RSA/.DSA/.EC`)
- no unexpected native `.so`
- Android lint PASS

## P5
אחרי P4 PASS reproducible:
- Launcher → Home
- Home RED → QuickHelp
- widget → QuickHelp
- static shortcut → Launcher/Home בלבד
- RTL / Dark Mode / 130% text / TalkBack בסיסי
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
- `LauncherActivity` exported boundary אינרטית בלבד
- `HomeActivity` / `QuickHelpActivity` / `MainActivity` / `SmsSentReceiver` הם `exported=false`
- static shortcut אינו מפעיל SOS ישירות
- RecentDispatchGuard fail-closed; recreation/process death אינם גורמים SMS כפול
- `makePrimary` / `removeContact` / clear / target changes transactional; כשל שמירה מחזיר מצב קודם וה-UI מודיע שהשינוי לא נשמר
- SecureStore fail-closed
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

כל ספק פעיל חייב exact RC/SHA checkout + `SOS_VERIFY_REPRODUCIBLE=1` + `ci/android_candidate_build.sh` + ללא החלשת gates + ללא release secrets + ללא תשלום + ללא public repo.

## NO-STANDBY
אם ספק חסום — עבור מיד לספק הבא או בצע עבודה ממשית שמקדמת APK/Release. אין לסיים רק ב„מחכה”.

## Google Play
- signed release נפרד מ-candidate.
- signed release רק דרך `ci/android_signed_release.sh` והמסלול המוגן.
- candidate AAB הוא `UNSIGNED_TEST` בלבד ואינו Play upload candidate.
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
