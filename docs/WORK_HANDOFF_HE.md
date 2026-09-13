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
  - `docs/CODESPACES_ONE_CLICK_HE.md`
- מהם בלבד נגזר ה-BUILD TARGET/RC הקפוא החי. אין להעדיף SHA ישן מהשיחה או מהמסמך הזה.

## BUILD TARGET בזמן עדכון המסמך
- Branch: `build/sos-rc-2026-09-13-bded12e6c65b1ad3b22dcd004d4a78ca026e28c7`
- SHA: `bded12e6c65b1ad3b22dcd004d4a78ca026e28c7`

אם Release Truth עבר ל-RC חדש יותר — החדש גובר אוטומטית.

## מצב מאומת
- ה-RC הנוכחי הוא full-SHA immutable.
- exact private RED target עובר canonicalization לפני duplicate guard; אותו endpoint משמש direct SMS, prepared SMS, WhatsApp והחייגן. מספר עמום נכשל-סגור.
- explicit resend אינו מוחק את guard הישן לפני שמירת guard חדש; confirmed-failure retry מדווח armed רק אם clear סינכרוני באמת הצליח.
- `check_phone_target_canonicalization.py`, `check_one_press_contract.py` ו-`check_recent_dispatch_guard.py` נועלים את החוזה.
- Codespaces/active failovers הם frozen-RC-only ו-reproducible.
- GitHub-hosted workflow על `bded12e6...` הופעל אוטומטית (run `34756734058`) אך הסתיים לפני runner עם `steps=null`/`logs=null`; זה INFRASTRUCTURE/QUOTA ולא CODE FAILURE. אין retry עיוור.
- אין עדיין artifact מאומת על ה-RC הנוכחי.
- אין להכריז APK/AAB מוכנים עד שיש artifact אמיתי עם `SOURCE_COMMIT` זהה ל-BUILD TARGET החי.

## מסלול ראשון ב-WORK — Codespaces
השתמש בקישור החי שב-`docs/CODESPACES_ONE_CLICK_HE.md`. בזמן עדכון מסמך זה:

`https://codespaces.new/michaels7482-commits/11/tree/build/sos-rc-2026-09-13-bded12e6c65b1ad3b22dcd004d4a78ca026e28c7?quickstart=1`

אין להפוך owner-only UI לעצירה: אם יצירת Codespace אינה אוטונומית במשטח הפעיל, עוברים מיד ל-provider הבא או לעבודה ממשית P1–P4. אין להחזיר למיכאל בקשת לחיצה כברירת מחדל.

`.devcontainer/devcontainer.json` משתמש ב-image immutable pinned by digest. `postCreateCommand` מפעיל `bash .devcontainer/sos_build.sh`, והוא מפעיל רק את `bash ci/android_candidate_build.sh` הקנוני.

Codespaces דורש `SOS_VERIFY_REPRODUCIBLE=1` + `SOS_REQUIRE_FROZEN_RC=1` באותה ריצה. אחרי PASS מותר לפרסם evidence רק לענף immutable פר-SHA:
`artifacts/sos-codespaces-<FULL_SOURCE_SHA>`.

אם ענף artifact לאותו SHA כבר קיים, idempotent PASS מותר רק אחרי complete nonempty evidence verification, exact-SHA status/manifest binding, remote verification JSON + SHA256SUMS + build-log content consistency, reproducibility PASS והשוואת APK/AAB byte-for-byte ל-build המקומי המאומת.

אין force-push ואין שינוי של candidate מתוך build.

## Contract של PASS
לא לקבל „נבנה” בלי כל אלה:
- `status.txt` / BUILD_STATUS = PASS
- `SOURCE_COMMIT.txt` = exact RC שנבנה
- APK אמיתי ולא ריק
- AAB אמיתי ולא ריק
- `REPRODUCIBILITY_PASS=1`
- `BUILD_LOG.txt` קיים ולא-ריק ומקורו ב-`build.log`; publisher מסרב publication אם הוא חסר
- במסלול branch קיים: complete nonempty evidence + verification JSON/SHA256SUMS/build-log consistency מול exact SHA וה-artifacts בפועל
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
- canonical phone endpoint אחד לפני dispatch; כל ערוצי החירום משתמשים באותו endpoint
- direct SMS attempt + prepared WhatsApp לאותו יעד ולאותה הודעה
- אין picker בזמן חירום
- אין target substitution
- אין WhatsApp UI automation
- `LauncherActivity` exported boundary אינרטית בלבד
- `HomeActivity` / `QuickHelpActivity` / `MainActivity` / `SmsSentReceiver` הם `exported=false`
- static shortcut אינו מפעיל SOS ישירות
- RecentDispatchGuard fail-closed; recreation/process death אינם גורמים SMS כפול
- clock rollback (`age < 0`) נשאר guarded; guard שפג תוקף נחשב expired רק אם clear סינכרוני הצליח
- process-resilient SMS failure callback מדווח clear success רק אם clear נשמר; אחרת clear-failed; לעולם אין auto-retry
- confirmed-failure Activity retry armed רק אם clear נשמר; explicit resend שומר guard ישן עד fresh guard persistence
- `makePrimary` / `removeContact` / clear / target changes transactional; כשל שמירה מחזיר מצב קודם וה-UI מודיע שהשינוי לא נשמר
- SecureStore fail-closed

## Failover אם Codespaces חסום
1. GitHub-hosted רק אם capacity זמינה; no-runner/no-steps/no-logs = infrastructure, ללא retry עיוור
2. CircleCI
3. Buildkite
4. Codemagic
5. Appcircle
6. Semaphore
7. Buddy רק אם provider gate הקנוני מתיר
8. ספק חינמי/private/no-card אחר שעומד ב-contract

GitLab direct CI מול private GitHub external repo אינו במסלול Free הפעיל. Floot/Replit אינם קנוניים אם הם דורשים wrapper/rewrite/source tree אחר.

כל ספק פעיל חייב exact frozen RC/SHA checkout + `SOS_VERIFY_REPRODUCIBLE=1` + `SOS_REQUIRE_FROZEN_RC=1` + `ci/android_candidate_build.sh` + ללא החלשת gates + ללא release secrets + ללא תשלום + ללא public repo.

## NO-STANDBY / NO-CLICK-BACK
אם ספק חסום — עבור מיד לספק הבא או בצע עבודה ממשית שמקדמת APK/Release. אין לסיים רק ב„מחכה”, ואין להחזיר למיכאל בקשת לחיצה/בחירת CI/branch/tool כברירת מחדל. פעולה שלו היא מוצא אחרון בלבד אחרי שמוצו המסלולים האוטונומיים המחוברים והחינמיים.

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
- פעולה אחת שבאמת רק מיכאל יכול לבצע ורק אחרי מיצוי המסלולים האוטונומיים

אין לבקש ממנו לבחור branch/tool/Gradle/CI/YAML.