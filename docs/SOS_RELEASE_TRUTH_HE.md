# SOS — מקור אמת לשחרור

עודכן: 17.09.2026

## CURRENT ACCEPTED RC — P4 BUILD OPEN

- BUILD TARGET הקפוא הנוכחי: `build/sos-rc-2026-09-17-82e39d0bb7e064186e1a7609c0374f0527f2305b`
- exact SHA: `82e39d0bb7e064186e1a7609c0374f0527f2305b`
- exact tree: `ab58b089efcca6460391070150795a833f19c793`
- T1 exact execution: **PASS** — `evidence/t1-82e39d0bb7e0-PASS-1137212470`, canonical preflight PASS, 77/77, clean post-run worktree and exact SHA/tree identity.
- independent combined Red Team: **PASS**. A release-changing confirmed-failure retry/durable-outcome gap was found and fixed before freeze; regression gate now enforces same-boot monotonic guarded explicit retry only.
- REFREEZE: **COMPLETE**. RC is immutable and must not move.
- P4: **OPEN** until real APK+AAB, same-run reproducibility and independent artifact verification pass on this exact SHA.

מסמך זה הוא מקור האמת התפעולי החי לפרויקט „לא מחכים לקצה”. היסטוריית ההחלטות המלאה נשמרת ב-Git; קוד וראיות Build קודמות תמיד לניסוח במסמך.

## 1. מקור אמת ומועמד Build

- מאגר פרטי: `michaels7482-commits/11`
- ענף פיתוח קנוני: `candidate/sos-integrated-2026-09-12`
- BUILD TARGET הקפוא הנוכחי: `build/sos-rc-2026-09-13-81af875`
- exact SHA: `81af875c04ef0e4342820c6f9415ee8ec52c1f3b`
- exact tree: `bc7fd733747942bb260d030cab79814d2759d372`
- זהו full-SHA immutable RC. אין להזיז RC קפוא; סיכון מוצר/אבטחה/פרובננס מהותי בתוך bytes/חוזה הבנייה של ה-RC → מתקנים candidate → יוצרים RC חדש.
- שינוי controller חיצוני שמבצע fresh resolution ובונה את ה-RC ב-worktree מבודד אינו נכנס ל-bytes של המוצר ואינו מזיז את ה-RC.
- artifact תקף רק אם `SOURCE_COMMIT.txt` והראיות קושרים בדיוק ל-SHA הקפוא שנבנה בפועל.
- לפני כל עבודה יש למשוך HEAD/refs טריים; אין להסתמך על SHA ישן מהשיחה.
- `2f7488a33ceea6a96c7137765b267ee82b5de3b7` וכל source ZIP / artifacts / Railway runs שנקשרו אליו הם **SUPERSEDED / DIAGNOSTIC HISTORY ONLY**. הם אינם ראיות שחרור של ה-RC הנוכחי ולעולם אינם יכולים לקדם P4 של `82e39d0...`.

### היסטוריית RC ולקחים שנשמרים

- `82e39d0...` הוא ה-RC הקנוני הנוכחי אחרי T1 PASS מלא ו-Red Team PASS. הוא כולל durable SENT/FAILED outcome recovery, explicit guarded retry proof, failover/config hardening, WidgetSetup exported-wrapper validation ו-static non-flashing beacon contract.
- `81af875...` הוא RC קודם ומעתה historical בלבד; אין להשתמש בו לקידום P4 הנוכחי.
- `2f7488a...` הוא RC קודם ומעתה נשמר להיסטוריה/אבחון בלבד.
- `fc8f1018...` הוחלף לאחר Red-Team של false-success UI + gate drift: המסלול האוטומטי יכול היה להתייחס לפתיחת `wa.me` בדפדפן כאילו WhatsApp עצמו פתוח, ובמקביל gate ישן עדיין דרש מ-`SmsSentReceiver` לנקות duplicate guard למרות שה-runtime הבטוח כבר אוסר זאת. רק WhatsApp/Business מותקנים נספרים כהצלחת handoff אוטומטי; browser/handler נשאר fallback user-mediated בלבד; הודעת הצלחת SMS מציינת WhatsApp רק אם הוא באמת נפתח; וה-gate דורש `GUARD_RETAINED=1` ואוסר `RecentDispatchGuard.clear` במקלט הרקע.
- `1fafe8b1...` הוחלף לאחר Red-Team של duplicate guard אחרי reboot. הקוד עבר ל-`elapsedRealtime + BOOT_COUNT` כדי לא להיות תלוי בשעון הקיר, וה-grace לאחר reboot הוגבל לחלון הכפילות הרגיל, 45 שניות.
- `5677d639...` הוחלף לאחר Red-Team של callback מאוחר: `SmsSentReceiver` ברקע אינו מנקה עוד `RecentDispatchGuard`; רק Activity חיה שמחזיקה את אותו opaque dispatch id רשאית לנקות guard לאחר failure מאומת.
- `1c2247ab...` הוחלף לאחר שנמצא notation בינלאומי עמום כגון `+972 (0) ...` / `9720...`. ה-canonicalizer נכשל-סגור ואינו מנחש endpoint.
- `ff426f46...` הוחלף לאחר שהמודל הוקשח כך ש-RED routing מחזיר canonical snapshot ולא raw endpoint.
- גרסאות ישנות יותר והסיבות להחלפתן נשמרות בהיסטוריית Git.

## 2. P1 — one-press safety truth

- 🔴 מתוך Home וה-home-screen widget → `QuickHelpActivity`.
- static shortcut אינו מפעיל SOS ישירות; הוא פותח Launcher/Home אינרטי.
- `HomeActivity`, `QuickHelpActivity`, `MainActivity` ו-`SmsSentReceiver` הם internal (`exported=false`), למעט boundary ה-Launcher המוגבל ו-`WidgetSetupActivity` exported צר שמאמת `ACTION_APPWIDGET_CONFIGURE` + widget ID ששייך ל-provider לפני delegation למסך setup הלא-exported.
- יעד RED הוא אדם פרטי מדויק שנבחר מראש בזמן רגוע. גופים רשמיים נשארים באזור נפרד ולעולם אינם target substitution.
- יעד חירום חייב להיות canonicalizable לפני persistence/dispatch.
- מספר ישראלי מקומי מוכר (`0...`) מומר ל-`+972...`; international חייב `+country...` או `00country...`.
- extension/pause/wait, סימנים לא-בטוחים, country-code zero-prefix ו-notation בינלאומי עמום עם trunk zero נכשלים-סגור. אין ניחוש יעד.
- `AppConfig.contactsFor(RED)` מחזיר canonical snapshots בלבד; יעד לא-כשיר מסונן.
- לפני direct SMS נבחר endpoint קנוני אחד; אותו endpoint משמש direct SMS, prepared SMS, WhatsApp והחייגן.
- callback state של direct SMS שומר canonical snapshot, ולכן failure/timeout fallbacks אינם גוזרים מחדש מספר raw.
- במסלול האוטומטי רק WhatsApp/Business מותקנים נספרים כ-WhatsApp opened. Browser/handler ל-`wa.me` הוא fallback מפורש בלבד ואינו יוצר false-success UI.
- אין picker בזמן חירום, אין target substitution, אין WhatsApp UI automation ואין auto-retry.

### Duplicate guard / callback

- מצב guard שומר רק שני עוגנים טכניים לא-רגישים: `SystemClock.elapsedRealtime()` ו-`Settings.Global.BOOT_COUNT`; אין מספר/שם/הודעה ואין wall-clock חדש.
- חלון הכפילות הרגיל הוא 45 שניות. אחרי reboot מוכח, grace שמרני הוא אותו חלון 45 שניות; לאחריו clear חייב להישמר סינכרונית או שנשארים guarded.
- guard נשמר סינכרונית לפני direct SMS; כשל persistence מבטל direct SMS ומשאיר רק fallbacks user-mediated.
- same-boot expiry מבוסס על monotonic time בלבד; שינוי שעה ידני/רשת אינו מקצר או מאריך את החלון.
- boot identity לא זמין, monotonic rollback בלתי-אפשרי או clear failure → fail-closed.
- uncertain timeout לעולם אינו משחרר direct retry אוטומטי.
- explicit resend הוא פעולה מודעת ועובר שוב במסלול שחייב לשמור fresh guard לפני direct SMS.
- `SmsSentReceiver` process-resilient אינו מנקה guard בשום result ואינו שולח/מנסה SMS. הוא מעביר רק opaque dispatch id + result בתוך package.
- durable outcome journal שומר `PENDING/SENT/FAILED` ללא מידע אישי. `PENDING/SENT` אינם נדרסים; `FAILED` יכול להתחלף רק לאחר הוכחה של fresh same-boot monotonic duplicate guard שנרשם אחרי תחילת ה-dispatch הישן ובתוך חלון 45 שניות. ambiguity → fail-closed.

## 3. פרטיות / אחסון / הרשאות

- private circle נשמר local-only ב-Android Keystore + AES/GCM; backup כבוי.
- SecureStore uses synchronous commit ונכשל-סגור. load failure נועל פעולות פרטיות ואינו דורס ciphertext קיים.
- שינויי target/primary/remove/clear transactional; כשל שמירה מחזיר state קודם.
- אין INTERNET, READ_SMS, RECEIVE_SMS, READ_CONTACTS, location, microphone או CALL_PHONE.
- SEND_SMS הוא ההרשאה הרגישה היחידה של ליבת one-press; Play release דורש הצהרה/אישור נפרדים.

## 4. P2–P3 — gates

שער סטטי קנוני: `python3 tools/preflight_all.py`.

T1 PASS מאומת ל-RC הנוכחי על exact SHA/tree, 77/77 + כל static product/release gates, clean tree ו-idempotent config apply. Static PASS לבדו עדיין אינו P4 PASS.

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

- אין עדיין APK/AAB מאומתים ל-`82e39d0bb7e064186e1a7609c0374f0527f2305b`, ולכן P4 נשאר OPEN.
- RC/Artifact של SHA אחר הוא historical/diagnostic בלבד ואסור להשתמש בו לקידום P4 של ה-RC הנוכחי.
- Railway repoless = REJECT until resource limit materially changes.
- GitHub-hosted infra-only runs (`steps=[]`, `runner_id=0`) אינם code evidence.
- self-hosted Windows controller fresh-resolves את שני מסמכי האמת, בונה את ה-full-SHA RC הנוכחי ב-worktree מבודד דרך `tools/local_p4_windows.ps1` → `ci/android_candidate_build.sh`, מאמת PASS/reproducibility/schema 3 ומעלה artifact immutable רק אם runner באמת מבצע את העבודה.
- `ci/codespaces_resume_exact_rc.sh` פותר RC בזמן ריצה משני מסמכי האמת ומפסיק fail-closed אם הם אינם זהים. יעדו כעת חייב להיות `82e39d0...`.
- אין retry עיוור של queued/infra-only path ואין לשנות runtime כדי להסתיר כשל תשתיתי.

### מסלולי P4 מאושרים וסדר חי

הסדר החי נקבע ב-`docs/EXECUTION_PRIORITY.md`:
1. `SOS_FINISH_NOW.cmd` — primary local finish path כאשר host זמין.
2. `SOS_BUILD_LOCAL_WINDOWS.cmd` / `tools/local_p4_windows.ps1` — direct local exact-RC fallback.
3. GitHub self-hosted Windows controller — parallel retrievable-artifact route כאשר runner Online.
4. Codespaces — frozen-RC-only, exact SHA, same-run reproducibility, immutable artifact branch.
5. CircleCI — רק אם already authorized/connected ובמסלול free/no-card.
6. Buildkite — רק אם authorized/connected ובמסלול free/no-card; canonical config קיים.
7. Codemagic — Individual free path כאשר connected ובתוך quota.
8. Appcircle — Starter free / conditional לפי build ceiling ו-authorization.
9. provider אחר רק אם private/no-card/non-PAYG ועומד באותו exact-SHA contract אחרי Value Gate.

Additional decisions:
- Local Windows P4: exact remote RC, detached exact-SHA worktree, Java 17, SDK 36 + Build Tools 36.0.0, Gradle 8.13, signing isolation וה-build הקנוני בלבד.
- GitHub self-hosted Windows הוא controller בלבד לאותו Local P4: candidate משמש להפעלה, אך ה-build עצמו מתבצע רק מה-RC הקפוא; artifact upload נעול ל-action SHA מלא, `if-no-files-found=error` ו-`overwrite=false`.
- Floot ARM64 / `tools/arm64_cloud_build.sh` = diagnostic only / NOT P4.
- Semaphore = DEFER תחת NO-PAYG; אין execute עד strictly-free hard billing block.
- אין כרטיס אשראי, אין repo ציבורי ואין החלשת gates כדי להשיג build.

## 6. P5 / P6 אחרי P4 בלבד

P5 emulator/UI — רק אחרי P4 PASS, על אותו APK וללא rebuild:
- gate: `ci/p5_gate_from_p4.sh`;
- Launcher → Home;
- Home RED → QuickHelp;
- widget → QuickHelp;
- static shortcut → Launcher/Home בלבד;
- RTL / Dark / 130% text / TalkBack;
- permission/no-SIM/WhatsApp/SMS-handler fallbacks;
- receipt חייב לקשור את אותו APK SHA256; `real_sms_sent=false` ב-emulator.

P6 physical Android + SIM — רק אחרי P5 PASS ועל אותו P4 APK:
- handoff: `ci/p5_to_p6_handoff.sh` → `ci/p6_physical_from_p5.sh`;
- receipt/result/p5Pass/APK SHA256 נבדקים לפני adb;
- בדיוק device פיזי מורשה אחד; emulator-like targets נדחים;
- SIM READY;
- single SIM / dual SIM / no-default-SMS;
- SEND_SMS allow/deny;
- success/failure/timeout + delayed callback;
- explicit resend / process death / reboot;
- WhatsApp standard/business/absent;
- widget after reboot;
- controller `P6_BINDING_REGRESSION_PASS` מוכיח fail-closed binding logic בלבד, לא P6 product PASS;
- אין P6 PASS עד carrier/SMS acceptance פיזי אמיתי.

אין לטעון P6 PASS מתוך emulator.

## 7. כלל עבודה

NO-STANDBY / NO-CLICK-BACK: אם provider חסום, עוברים לספק הבא או לעבודה ממשית שמקדמת את אותו gate. אין להחזיר למיכאל בחירת branch/tool/Gradle/CI. פעולה של owner היא מוצא אחרון בלבד אחרי שמוצו המסלולים האוטונומיים, המחוברים, החינמיים והבטוחים.