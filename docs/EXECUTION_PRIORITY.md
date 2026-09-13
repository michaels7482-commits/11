# SOS — סדר ביצוע קנוני עד Android APK/AAB מאומתים

עודכן: 13.09.2026

המטרה: להגיע מהר ככל האפשר ל-APK/AAB מקצועיים ומאומתים, בלי להקריב בטיחות, פרטיות, נגישות או provenance. היסטוריית החלטות נשמרת ב-Git; המסמך הזה מתאר רק את סדר העבודה החי.

## P0 — SOURCE OF TRUTH / RECONCILIATION

- repo פרטי: `michaels7482-commits/11`
- branch פעיל: `candidate/sos-integrated-2026-09-12`
- BUILD TARGET קפוא: `build/sos-rc-2026-09-13-1fafe8b1a6c348cb3bc22ac42cb1677664841508`
- exact SHA: `1fafe8b1a6c348cb3bc22ac42cb1677664841508`
- `docs/SOS_RELEASE_TRUTH_HE.md` חייב להצביע לאותו RC בדיוק.
- לפני כל שינוי/build: fresh fetch של candidate, Release Truth וה-RC ref.
- RC קפוא אינו זז. סיכון מהותי → fix candidate → RC חדש.
- docs-only commits אחרי RC אינם מחייבים RC חדש אם runtime/build contract לא השתנה.

## P1 — ליבת הצלה / one-press

חובה לשמור תמיד:
- RED exact private target שנבחר בזמן רגוע;
- אותו canonical endpoint בכל ערוצי החירום;
- no picker / no target substitution / no official auto-target;
- direct SMS רק אחרי durable duplicate guard;
- no auto-retry;
- process death / recreation / clock rollback fail-closed;
- callback failure/timeout fallbacks נשארים על canonical snapshot של אותו dispatch;
- background `SmsSentReceiver` לעולם אינו מנקה guard, אינו שולח ואינו מנסה SMS; stale callback אינו יכול לפגוע ב-dispatch חדש;
- explicit resend עובר שוב במסלול guarded;
- ambiguous phone / extension / pause / wait / international trunk-zero notation נכשל-סגור בזמן רגוע ובזמן dispatch;
- `contactsFor(RED)` מחזיר canonical snapshots בלבד; יעד RED לא-כשיר מסונן;
- SecureStore / private-circle mutations transactional + fail-closed.

### Frontier פעיל ל-Red-Team

לחפש רק סיכונים שיכולים לשנות החלטת שחרור, במיוחד:
1. duplicate/retry races;
2. exact-target continuity;
3. process death / delayed platform callbacks;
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
- phone target canonicalization + RED snapshots + trunk-prefix rejection;
- RecentDispatchGuard;
- SMS receiver evidence: guard retained in background callbacks;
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

- GitHub-hosted הופעל על ה-RC הנוכחי אך לא הוקצה runner; אין steps ואין artifact. סיווג: Infrastructure/Quota בלבד.
- אין לבצע retry עיוור של אותו hosted path.
- אין עדיין APK/AAB מאומתים ל-RC הנוכחי.

### סדר failover פעיל

1. Codespaces — רק אם ניתן להפעיל ללא billing/owner burden; exact frozen RC, same-run reproducibility, immutable artifact branch.
2. CircleCI.
3. Buildkite.
4. Codemagic.
5. Appcircle.
6. Semaphore.
7. Local Windows P4 — מסלול מרכזי כאשר סביבת Windows עם Android Studio SDK זמינה.
8. provider חינמי/private/no-card אחר שעומד באותו contract.

Buddy נשאר DEFER עד שה-provider gate מתיר. GitLab direct private-GitHub external אינו Free active path. Floot/Replit אינם קנוניים אם הם דורשים wrapper/rewrite. ARM64 cloud script הוא diagnostic בלבד ואינו P4.

### Local Windows P4

- launcher: `SOS_BUILD_LOCAL_WINDOWS.cmd`
- runner: `tools/local_p4_windows.ps1`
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
- success/failure evidence נשמר ב-`%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT\<SHA>`.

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
- explicit resend after failure/process death;
- WhatsApp standard/business/absent;
- widget after reboot.

אין להסיק P6 מ-emulator.

## כלל עבודה

NO-STANDBY / NO-CLICK-BACK. אם מסלול build חסום, עוברים למסלול הבא או מבצעים עבודה ממשית P1–P4. אין להחזיר למיכאל branch/tool/Gradle/CI או מספרי שגיאה. מדווחים לו רק במונחים אנושיים: התקדמות, סיכון שנמצא ותוקן, artifact אמיתי, או פעולה יחידה שרק הוא יכול לבצע אחרי מיצוי המסלולים האוטונומיים.
