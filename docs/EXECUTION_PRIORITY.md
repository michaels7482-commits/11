# SOS — סדר ביצוע קנוני עד Android APK/AAB מאומתים

עודכן: 14.09.2026

המטרה: להגיע מהר ככל האפשר ל-APK/AAB מקצועיים ומאומתים, בלי להקריב בטיחות, פרטיות, נגישות או provenance. היסטוריית החלטות נשמרת ב-Git; המסמך הזה מתאר רק את סדר העבודה החי.

## P0 — SOURCE OF TRUTH / RECONCILIATION

- repo פרטי: `michaels7482-commits/11`
- branch פעיל: `candidate/sos-integrated-2026-09-12`
- BUILD TARGET קפוא: `build/sos-rc-2026-09-13-2f7488a33ceea6a96c7137765b267ee82b5de3b7`
- exact SHA: `2f7488a33ceea6a96c7137765b267ee82b5de3b7`
- `docs/SOS_RELEASE_TRUTH_HE.md` חייב להצביע לאותו RC בדיוק.
- לפני כל שינוי/build: fresh fetch של candidate, Release Truth וה-RC ref.
- RC קפוא אינו זז. סיכון מהותי → fix candidate → RC חדש.
- docs-only/CI-only commits אחרי RC אינם מחייבים RC חדש אם runtime/build contract לא השתנה.
- controller חיצוני רשאי להתקדם ללא RC חדש רק כשהוא fresh-resolves את מסמכי האמת ובונה את ה-RC הקפוא ב-detached worktree; אסור לו לבנות את ה-candidate עצמו.
- `fc8f1018...` הוחלף לאחר Red-Team של false-success UI + gate drift: רק WhatsApp/Business מותקנים נספרים כהצלחת handoff אוטומטי; browser/handler נשאר fallback user-mediated; SMS success אינו טוען ש-WhatsApp פתוח אם הוא לא נפתח; ו-gate ה-one-press אוסר ניקוי duplicate guard ב-`SmsSentReceiver` ודורש `GUARD_RETAINED=1`.
- `1fafe8b1...` הוחלף כי wall-clock-free reboot guard השתמש ב-grace של 5 דקות. ה-RC הבא הגביל reboot grace לאותו חלון 45 שניות של guard רגיל כדי לא לפגוע ב-one-press לאורך דקות אחרי reboot.

## P1 — ליבת הצלה / one-press

חובה לשמור תמיד:
- RED exact private target שנבחר בזמן רגוע;
- אותו canonical endpoint בכל ערוצי החירום;
- no picker / no target substitution / no official auto-target;
- direct SMS רק אחרי durable duplicate guard;
- no auto-retry;
- process death / recreation fail-closed;
- duplicate guard חדש מבוסס monotonic elapsed time + Android boot count, ללא wall-clock persistence חדש;
- same-boot expiry אחרי 45 שניות; proven reboot grace מוגבל לאותו חלון 45 שניות; boot identity לא זמין / impossible rollback / clear failure → guarded;
- callback failure/timeout fallbacks נשארים על canonical snapshot של אותו dispatch;
- background `SmsSentReceiver` לעולם אינו מנקה guard, אינו שולח ואינו מנסה SMS; stale callback אינו יכול לפגוע ב-dispatch חדש;
- explicit resend עובר שוב במסלול guarded;
- automatic WhatsApp success means installed WhatsApp/Business only; generic browser/handler is user-mediated fallback and must not create false-success UI;
- ambiguous phone / extension / pause / wait / international trunk-zero notation נכשל-סגור בזמן רגוע ובזמן dispatch;
- `contactsFor(RED)` מחזיר canonical snapshots בלבד; יעד RED לא-כשיר מסונן;
- SecureStore / private-circle mutations transactional + fail-closed.

### Frontier פעיל ל-Red-Team

לחפש רק סיכונים שיכולים לשנות החלטת שחרור, במיוחד:
1. duplicate/retry races;
2. exact-target continuity;
3. process death / reboot / delayed platform callbacks;
4. stale persisted one-tap state;
5. permission/SIM/WhatsApp failure paths;
6. false-success UI/evidence;
7. exported entrypoints / intent injection.

אין לבצע שינוי runtime רק לצורך ניקיון ארכיטקטוני אם אין סיכון מוכח.

## P2–P3 — static product/release gates

שער יחיד: `python3 tools/preflight_all.py`.

לפני RC חדש יש לוודא שה-gates תואמים ל-runtime החדש ואינם דורשים contract ישן. Gates מרכזיים:
- source/generated cleanliness;
- entrypoint security;
- secure store fail-closed;
- one-press contract;
- automatic WhatsApp handoff counts installed app only; browser fallback is explicit/user-mediated;
- phone target canonicalization + RED snapshots + trunk-prefix rejection;
- RecentDispatchGuard monotonic/boot-aware + reboot grace == normal duplicate window;
- SMS receiver evidence: guard retained in background callbacks + no guard clear;
- provider/frozen-RC/reproducibility contracts;
- local Windows P4 contract;
- Codespaces artifact completeness + consistency;
- hosted RC workflow;
- toolchain / Build Tools 36.0.0 / 16KB / unsigned AAB proof;
- Android 16 / Play readiness.

Static PASS אינו P4 PASS.

## P4 — Build / Artifact

פקודה קנונית יחידה: `bash ci/android_candidate_build.sh`.

PASS דורש exact same SHA + same-run reproducibility + APK + AAB + lint + build log + hashes + package/version/sdk/permission/signature/16KB evidence.

### מצב עכשיו

- אין עדיין APK/AAB מאומתים ל-RC הנוכחי.
- GitHub-hosted על exact SHA `2f7488a33ceea6a96c7137765b267ee82b5de3b7` הסתיים לפני runner/steps/logs (`runner_id=0`, `steps=[]`) ולכן מסווג Infrastructure/Quota בלבד, לא code failure.
- self-hosted Windows controller fresh-resolves את ה-RC, מפעיל `tools/local_p4_windows.ps1` ואת `ci/android_candidate_build.sh`, ודורש artifact immutable עם PASS/reproducibility/schema 3/build log. `runner_id=null` + `steps=[]` פירושו runner offline/unallocated, לא code failure.
- `runs-on` של ה-controller נשאר `[self-hosted, Windows, X64]`; custom label אינו תנאי לקבלת העבודה.
- אין לבצע retry עיוור של queued path ואין לשנות workflow שוב בלי execution evidence חדש.
- מסלול הסיום הראשי הוא local direct P4 דרך `SOS_FINISH_NOW.cmd`; הוא מנסה להעלות את runner כ-best-effort, אך תמיד ממשיך ל-local P4 ישיר גם אם Actions נשאר queued.

### Value Gate לפני כל זרוע חדשה

ספק/מקור/כלי חינמי אינו נכנס לעבודה רק משום שהוא זמין. לפני פתיחת זרוע חדשה חייב להיות gap קונקרטי ב-build/evidence/acceptance והסתברות סבירה שהזרוע תשנה את ההחלטה, תסגור P4, תחשוף root cause, תמנע false PASS או תחזק provenance/reproducibility/artifact retrieval. אם config/adapter/decision כבר קיים ותלות רלוונטית לא השתנתה — REUSE/DUPLICATE במקום בנייה מחדש. כל זרוע מסתיימת ב-ADOPT+APPLY, VERIFY/BENCHMARK, REJECT, DEFER עם trigger לחזרה, או DUPLICATE/REUSE.

### סדר failover פעיל

1. `SOS_FINISH_NOW.cmd` — מסלול ראשי: best-effort runner start ואז Local Windows P4 ישיר על exact frozen RC, בלי תלות ב-Actions.
2. `SOS_BUILD_LOCAL_WINDOWS.cmd` / `tools/local_p4_windows.ps1` — direct local P4 fallback, exact frozen RC + same-run reproducibility + local evidence.
3. GitHub self-hosted Windows controller — ערוץ מקביל ל-artifact retrievable כאשר runner Online; אינו חסם למסלול 1/2.
4. Codespaces — exact frozen RC, same-run reproducibility, immutable artifact branch.
5. CircleCI.
6. Buildkite — מסלול Free/no-card מאומת; hosted Linux כולל Docker, וה-config הקנוני כבר קיים.
7. Codemagic — config קיים למסלול האישי החינמי; כפוף למכסה החיה.
8. Appcircle — CONDITIONAL: adapter קיים; authorization נדרש ומגבלת build time מחייבת fail-fast אם אינה מספיקה.
9. provider חינמי/private/no-card/non-PAYG אחר שעומד באותו contract.

Semaphore עובר ל-DEFER תחת NO-PAYG: המודל הרשמי הנוכחי כולל free credits אך cloud usage ממשיך pay-as-you-go מעבר להם. אין לנסות שוב אלא אם התנאים הרשמיים משתנים למסלול strictly-free עם hard billing block. Buddy נשאר DEFER עד שה-provider gate מתיר. GitLab direct private-GitHub external אינו Free active path. Floot/Replit אינם קנוניים אם הם דורשים wrapper/rewrite. ARM64 cloud script הוא diagnostic בלבד ואינו P4.

### Local Windows P4

- launcher ראשי: `SOS_FINISH_NOW.cmd` — best-effort `tools/start_sos_ci.ps1`, ואז direct `SOS_BUILD_LOCAL_WINDOWS.cmd` גם אם runner לא עלה;
- launcher ישיר: `SOS_BUILD_LOCAL_WINDOWS.cmd`;
- runner: `tools/local_p4_windows.ps1`;
- source truth נקרא מ-fresh-fetched candidate commit, לא מה-checkout המקומי הישן;
- remote RC מאומת לפני build;
- detached exact-SHA worktree זמני;
- Git-for-Windows/MSYS בלבד, WSL bash נדחה;
- Python 3 אמיתי בלבד;
- Java 17;
- Android SDK platform 36 + Build Tools 36.0.0;
- Gradle 8.13 verified;
- release signing vars אסורים;
- `SOS_VERIFY_REPRODUCIBLE=1` + `SOS_REQUIRE_FROZEN_RC=1`;
- delegation only to `ci/android_candidate_build.sh`;
- success/failure evidence נשמר ב-`%USERPROFILE%\\LO_MEHAKIM_SOS_OUTPUT\\<SHA>` במסלול ידני; controller מחובר שומר אותו גם כ-GitHub artifact immutable בשם source SHA.

## P5 — emulator / UI acceptance

רק אחרי P4 PASS:
- Launcher → Home;
- Home RED → QuickHelp;
- widget → QuickHelp;
- static shortcut → Launcher/Home בלבד;
- RTL / Dark / 130% text / TalkBack;
- permission denied / no SIM / no SMS handler / WhatsApp absent fallbacks.

## P6 — physical Android + SIM

לפני public release:
- single SIM;
- dual SIM;
- no default SMS subscription;
- SEND_SMS allow/deny;
- SMS success/failure/uncertain timeout/delayed callback;
- explicit resend after failure/process death/reboot;
- WhatsApp standard/business/absent;
- widget after reboot.

אין להסיק P6 מ-emulator.

## כלל עבודה

NO-STANDBY / NO-CLICK-BACK. אם מסלול build חסום, עוברים למסלול הבא או מבצעים עבודה ממשית P1–P4. אין להחזיר למיכאל branch/tool/Gradle/CI או מספרי שגיאה. מדווחים לו רק במונחים אנושיים: התקדמות, סיכון שנמצא ותוקן, artifact אמיתי, או פעולה יחידה שרק הוא יכול לבצע אחרי מיצוי המסלולים האוטונומיים.
