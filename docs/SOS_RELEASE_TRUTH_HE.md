# SOS — מקור אמת לשחרור

עודכן: 13.09.2026

מסמך זה הוא מקור האמת התפעולי החי לפרויקט „לא מחכים לקצה”. היסטוריית ההחלטות המלאה נשמרת ב-Git; המסמך החי נשאר קצר כדי למנוע drift. קוד וראיות Build קודמות תמיד לניסוח במסמך.

## 1. מקור אמת ומועמד Build

- מאגר פרטי: `michaels7482-commits/11`
- ענף פיתוח קנוני: `candidate/sos-integrated-2026-09-12`
- BUILD TARGET הקפוא הנוכחי: `build/sos-rc-2026-09-13-1fafe8b1a6c348cb3bc22ac42cb1677664841508`
- exact SHA: `1fafe8b1a6c348cb3bc22ac42cb1677664841508`
- זהו full-SHA immutable RC. אין להזיז RC קפוא; סיכון מוצר/אבטחה/פרובננס מהותי → מתקנים candidate → יוצרים RC חדש.
- artifact תקף רק אם `SOURCE_COMMIT.txt` והראיות קושרים בדיוק ל-SHA הקפוא שנבנה בפועל.
- לפני כל עבודה יש למשוך HEAD/refs טריים; אין להסתמך על SHA ישן מהשיחה.

### למה RC זה החליף את הקודמים האחרונים

- `5677d639...` הוחלף לאחר Red-Team של callback מאוחר: `SmsSentReceiver` ברקע יכול היה לקבל failure ישן ולנקות guard שכבר שייך לניסיון חדש. ב-RC הנוכחי המקלט ברקע **לעולם אינו מנקה** `RecentDispatchGuard`; הוא רק מעביר תוצאה באמצעות dispatch id אטום. רק Activity חיה שמחזיקה את אותו dispatch רשאית לנקות guard לאחר failure מאומת. callback ישן אינו יכול לפגוע בניסיון חדש.
- `1c2247ab...` הוחלף לאחר שנמצא notation בינלאומי עמום כגון `+972 (0) ...` / `9720...`. ה-canonicalizer נכשל-סגור על trunk-prefix בינלאומי עמום ואינו מנחש endpoint.
- `ff426f46...` הוחלף לאחר שהמודל הוקשח כך ש-RED routing מחזיר canonical snapshot ולא raw endpoint; gate הותאם לחוזה החדש.
- גרסאות ישנות יותר והסיבות להחלפתן נשמרות בהיסטוריית Git של מסמך זה.

## 2. P1 — one-press safety truth

- 🔴 מתוך Home וה-home-screen widget → `QuickHelpActivity`.
- static shortcut אינו מפעיל SOS ישירות; הוא פותח Launcher/Home אינרטי.
- `HomeActivity`, `QuickHelpActivity`, `MainActivity` ו-`SmsSentReceiver` הם internal (`exported=false`), למעט boundary ה-Launcher המוגבל.
- יעד RED הוא אדם פרטי מדויק שנבחר מראש בזמן רגוע. גופים רשמיים נשארים באזור נפרד ולעולם אינם target substitution.
- יעד חירום חייב להיות canonicalizable לפני persistence/dispatch.
- מספר ישראלי מקומי מוכר (`0...`) מומר ל-`+972...`; international חייב `+country...` או `00country...`.
- extension/pause/wait, סימנים לא-בטוחים, country-code zero-prefix ו-notation בינלאומי עמום עם trunk zero כגון `+972 (0) ...` נכשלים-סגור. אין ניחוש יעד.
- `AppConfig.contactsFor(RED)` מחזיר canonical snapshots בלבד; יעד לא-כשיר מסונן. `setOneTapContact` מסרב לשמור יעד לא-כשיר, ו-oneTap persisted ישן מנוטרל בלי למחוק את איש הקשר עצמו.
- לפני direct SMS נבחר endpoint קנוני אחד; אותו endpoint משמש direct SMS, prepared SMS, WhatsApp והחייגן.
- callback state של direct SMS שומר canonical snapshot, ולכן failure/timeout fallbacks אינם גוזרים מחדש מספר raw.
- אין picker בזמן חירום, אין target substitution, אין WhatsApp UI automation ואין auto-retry.

### Duplicate guard / callback

- `RecentDispatchGuard` הוא timestamp-only, חלון 45 שניות, ללא מספר/שם/הודעה.
- guard נשמר סינכרונית לפני direct SMS; כשל persistence מבטל direct SMS ומשאיר רק fallbacks user-mediated.
- clock rollback נשאר guarded; expired guard נחשב מנוקה רק אם clear סינכרוני הצליח.
- uncertain timeout לעולם אינו משחרר direct retry אוטומטי.
- explicit resend אינו יוצר gap לא-מוגן: הוא עובר שוב למסלול שחייב לשמור fresh guard לפני direct SMS.
- `SmsSentReceiver` process-resilient **אינו מנקה guard בשום result** ואינו שולח/מנסה SMS. הוא מעביר רק opaque dispatch id + result בתוך package.
- Activity חיה רשאית לנקות guard רק לאחר relay של failure מאומת ששייך ל-dispatch שהיא מחזיקה. אם Activity איננה, guard נשאר fail-closed; המשתמש עדיין יכול לבחור explicit resend.

## 3. פרטיות / אחסון / הרשאות

- private circle נשמר local-only ב-Android Keystore + AES/GCM; backup כבוי.
- SecureStore uses synchronous commit ונכשל-סגור. load failure נועל פעולות פרטיות ואינו דורס ciphertext קיים.
- שינויי target/primary/remove/clear transactional; כשל שמירה מחזיר state קודם.
- אין INTERNET, READ_SMS, RECEIVE_SMS, READ_CONTACTS, location, microphone או CALL_PHONE.
- SEND_SMS הוא ההרשאה הרגישה היחידה של ליבת one-press; Play release דורש הצהרה/אישור נפרדים.

## 4. P2–P3 — gates

שער סטטי קנוני: `python3 tools/preflight_all.py`.

הוא חייב לכלול, בין היתר:
- generated/source cleanliness;
- entrypoint/exported security;
- SecureStore fail-closed + transactional feedback;
- one-press exact target;
- phone canonicalization + model RED canonical snapshots + trunk-prefix fail-closed;
- duplicate guard / clock rollback;
- background SMS receiver guard-retention + no retry/send;
- provider/signing isolation;
- frozen full-SHA RC binding;
- reproducible provider contracts;
- Codespaces publication completeness/consistency;
- exact Build Tools 36.0.0 + mandatory 16KB zipalign;
- unsigned candidate AAB byte-level proof;
- Android 16 / Play readiness.

אין PASS על סמך static gates בלבד; P4 דורש execution evidence על אותו SHA.

## 5. P4 — Build truth

פקודת build קנונית יחידה: `bash ci/android_candidate_build.sh`.

PASS דורש באותה ריצה ובאותו SHA:
- APK + AAB אמיתיים ולא ריקים;
- `SOURCE_COMMIT.txt` exact SHA;
- status PASS + build log לא-ריק;
- `REPRODUCIBILITY_PASS=1`;
- lint PASS;
- package/version/minSdk/targetSdk/permissions verified;
- Build Tools `36.0.0` exact;
- APK signature verification;
- mandatory `zipalign -P 16` PASS;
- no unexpected native `.so`;
- `ARTIFACT_VERIFICATION.json` schemaVersion 3, `zipalign16k=PASS`, `aabSignatureState=UNSIGNED_VERIFIED`, `playUploadReady=false`;
- SHA-256 ל-APK/AAB;
- candidate signing isolation; release secrets אסורים.

### מצב execution כרגע

- GitHub-hosted workflow הופעל על RC הנוכחי אך הסתיים לפני הקצאת runner (`steps=[]`, `runner_id=0`) וללא artifact. זה **Infrastructure/Quota**, לא code failure. אין retry עיוור.
- אין עדיין APK/AAB מאומתים ל-RC הנוכחי ולכן אסור להכריז P4 PASS.

### מסלולי P4 מאושרים

- Codespaces / CircleCI / Buildkite / Codemagic / Appcircle / Semaphore: frozen-RC-only, exact SHA, same-run reproducibility, canonical build entrypoint.
- Local Windows: `SOS_BUILD_LOCAL_WINDOWS.cmd` → `tools/local_p4_windows.ps1`. המסלול מושך Release Truth חי מה-candidate בלי להזיז checkout פתוח, מאמת remote RC, בונה detached exact-SHA worktree, דורש Git-for-Windows/MSYS, Python 3, Java 17, Android SDK 36 + Build Tools 36.0.0, שומר signing isolation ומאציל רק ל-build הקנוני. success/failure evidence נשמר מחוץ ל-repo.
- `tools/arm64_cloud_build.sh` הוא **diagnostic only / NOT P4**: הוא אינו מפיק את חוזה APK+AAB הקנוני ומשתמש בכלי ARM64 חלופיים. אסור להשתמש בו כראיית שחרור.
- GitLab direct external private GitHub אינו במסלול Free הפעיל; Floot/Replit אינם P4 קנוניים כאשר נדרש wrapper/rewrite מתחרה.
- אין כרטיס אשראי, אין repo ציבורי ואין החלשת gates כדי להשיג build.

## 6. P5 / P6 אחרי P4 בלבד

P5 emulator/UI:
- Launcher → Home;
- Home RED → QuickHelp;
- widget → QuickHelp;
- static shortcut → Launcher/Home בלבד;
- RTL / Dark / 130% text / TalkBack;
- permission/no-SIM/WhatsApp/SMS-handler fallbacks.

P6 physical Android + SIM:
- single SIM / dual SIM / no-default-SMS;
- SEND_SMS allow/deny;
- success/failure/timeout + delayed callback;
- WhatsApp standard/business/absent;
- widget after reboot.

אין לטעון P6 PASS מתוך emulator.

## 7. כלל עבודה

NO-STANDBY / NO-CLICK-BACK: אם provider חסום, עוברים לספק הבא או לעבודה ממשית P1–P4. אין להחזיר למיכאל בחירת branch/tool/Gradle/CI. פעולה של owner היא מוצא אחרון בלבד אחרי שמוצו המסלולים האוטונומיים, המחוברים, החינמיים והבטוחים.
