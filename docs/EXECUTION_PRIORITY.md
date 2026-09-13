# SOS — סדר ביצוע קנוני עד מוצר Android מקצועי

עודכן: 13.09.2026

המטרה: להגיע מהר ככל האפשר ל-Android APK/AAB מקצועיים, בלי להקריב בטיחות, נגישות, פרטיות או יכולת תחזוקה עתידית.

## P0 — SOURCE OF TRUTH / RECONCILIATION
- repo פרטי: `michaels7482-commits/11`
- branch פעיל: `candidate/sos-integrated-2026-09-12`
- BUILD TARGET קפוא נוכחי: `build/sos-rc-2026-09-13-ff426f46020fadafbd9d9a1c669b15dcb0007596` / `ff426f46020fadafbd9d9a1c669b15dcb0007596`.
- זהו full-SHA immutable RC.
- למשוך HEAD/refs טריים לפני שינוי, בדיקה או build.
- כל evidence חייב exact SHA.
- RC קפוא אינו זז; סיכון מוצר/אבטחה/פרובננס מהותי → invalidate → fix candidate → RC חדש.
- RC `02762ca2...` הוחלף כי RED routing ברמת המודל עדיין יכול היה להחזיר איש קשר שמספרו אינו canonicalizable, ו-oneTap persisted ישן כזה יכול היה להישאר פעיל. ה-RC הנוכחי מסנן target כזה מ-`contactsFor(RED)`, מסרב לשמור אותו ב-`setOneTapContact`, מנקה persisted oneTap id לא-כשיר בטעינה/שמירה בלי למחוק את איש הקשר, ונועל זאת ב-phone target gate.
- RC `1d24523a...` הוחלף כי calm one-tap setup יכול היה לשמור יעד שמספרו ייכשל-סגור רק ברגע חירום. ה-RC הבא מריץ את אותו canonicalizer לפני persistence ומחזיר ל-target selection אם המספר עמום/עם extension/pause.
- RC `b4d63407...` הוחלף כי canonicalizer ישן הסיר כל non-digit ועלול היה לצרף extension/pause digits למספר יעד. ה-RC הבא allowlists רק formatting רגיל, מקבל `+` יחיד רק בתחילת המספר, ודוחה extension/pause/wait fail-closed.
- RC `dbbd00bb...` הוחלף כי Windows P4 בחר `python` לפי עצם קיום הפקודה. המסלול הנוכחי דורש executable Python 3 probe, fallback מאומת ל-`py -3`, ודוחה Windows Store aliases/non-Python3.
- RC `8ab50a38...` הוחלף כי Red-Team של המסלול המקומי מצא שתי דרישות provenance/host מהותיות: בחירת ה-RC הסתמכה על docs מה-checkout המקומי שעלולים להיות stale, ו-`bash` מה-PATH עלול להיות WSL במקום Git-for-Windows. המסלול עושה fresh fetch ל-`origin/candidate/sos-integrated-2026-09-12`, קורא את שני מסמכי האמת ישירות מה-commit שנמשך באמצעות `git show` בלי להזיז את ה-worktree, ומקבל רק Git Bash/MSYS עם `cygpath` ו-`MINGW/MSYS/CYGWIN`; WSL נדחה fail-closed. `check_local_windows_p4.py` נועל את ההתנהגות הזאת.
- RC `66e05b9f...` הוחלף כי מסלול Windows המקומי הקיים עקף את `ci/android_candidate_build.sh` ולכן לא יכול היה לספק P4 canonical evidence. המסלול החדש מוסיף `SOS_BUILD_LOCAL_WINDOWS.cmd` + `tools/local_p4_windows.ps1`: exact remote full-SHA RC, detached worktree מבודד, Android Studio SDK מקומי רק עם android-36 + Build Tools 36.0.0, Java 17, `SOS_VERIFY_REPRODUCIBLE=1` + `SOS_REQUIRE_FROZEN_RC=1`, והאצלה רק ל-`bash ci/android_candidate_build.sh`. אין קבלת Android SDK licenses אוטומטית; signing isolation נשמר; failure evidence נשמר מחוץ ל-worktree.
- RC `bded12e6...` הוחלף לאחר Red-Team של post-dispatch fallback: ה-endpoint הקנוני נבחר לפני ה-dispatch, אך callback של SMS failure/timeout שמר את אובייקט איש הקשר הגולמי וה-fallback יכול היה לגזור מחדש יעד מ-`contact.phone`. ה-RC הבא מקפיא snapshot של אותו `canonicalPhone` בתוך callback state לפני שליחת SMS; failure/timeout WhatsApp/SMS/dialer משתמשים רק ב-snapshot הקנוני. `check_phone_target_canonicalization.py` נועל זאת.
- RC `54fbf2ed...` הוחלף כי ה-candidate השלים runtime safety מהותי: endpoint קנוני נגזר לפני duplicate-guard persistence; explicit resend אינו פותח פער לא-מוגן; וכשל synchronous clear אינו מדווח עוד כ-retry armed.
- RC `7a23c0b1...` הוחלף כי direct SMS ו-WhatsApp לא היו קשורים לאותו endpoint קנוני: SMS השתמש במספר השמור ו-WhatsApp הפעיל normalization נפרד. מספר ישראלי מקומי 9–10 ספרות מומר ל-`+972`; international חייב `+`/`00`; bare ambiguous ו-international zero-prefix נכשלים-סגור.
- RC `e8edab9c...` הוחלף לאחר הוספת GitHub-hosted P4 frozen-RC workflow וה-gate שלו ל-preflight. ה-workflow דורש same-run reproducibility, frozen-RC mode, JDK17, immutable action SHAs, canonical build ו-exact-SHA evidence. על RC הנוכחי run `34758981642`, job `103728271902`, הסתיים לפני runner עם `steps=null` ו-`logs=null`; Infrastructure/Quota בלבד, ללא code signal וללא retry עיוור.
- RC `095ea869...` הוחלף כי active failovers עדיין יכלו לבנות moving candidate ולבזבז free minutes/ליצור artifacts שאינם Build Target. כל P4 provider פעיל חייב `SOS_REQUIRE_FROZEN_RC=1`, RC-only triggers ו-full-SHA binding.
- RC `11b625c8...` הוחלף כי complete nonempty evidence לבדו לא הוכיח שהראיות הקיימות עקביות עם bytes של ה-APK/AAB. remote verification JSON, SHA256SUMS, build-log PASS marker ו-BUILD_STATUS חייבים exact source binding.
- RC `36110e5d...` הוחלף כי idempotent Codespaces publication לא חייב את כל סט הראיות הלא-ריק על artifact branch קיים.
- RC `30138b81...` הוחלף כי process-resilient SMS failure callback דיווח retry-guard clear בלי לבדוק אם synchronous clear נשמר.
- RC `08c1ccae...` נפסל בגלל duplicate-guard clock rollback risk.
- RC `33d9379...` הוחלף כי Codespaces publisher אפשר build log אופציונלי.
- RC `99bf95d...` הוחלף כי image הבנייה הקודם לא הוכיח במפורש Build Tools 36.0.0 ובגלל toolchain gate ישן.

## P1 — ליבת הצלה / one-press
- 🔴 מתוך Home + widget → `QuickHelpActivity`.
- widget הוא one-press אמיתי דרך app-created `PendingIntent`.
- static shortcut → `LauncherActivity` אינרטית → Home; אין direct SOS.
- Home/QuickHelp/Main/SmsSentReceiver נשארים `exported=false`.
- exact private RED target; model-level RED routing מחזירה רק targets עם endpoint canonicalizable.
- OneTap calm setup מריץ canonical validation לפני persistence; extension/pause/wait או מספר עמום אינם נשמרים כ-active one-tap.
- לפני dispatch נגזר endpoint טלפון קנוני יחיד. canonicalizer דוחה extension/pause/wait, מקבל `+` רק בתחילת המספר, ונכשל-סגור על syntax עמום.
- endpoint זה מוקפא גם ל-callback state של direct SMS כך שכל post-dispatch fallback משתמש באותו endpoint בדיוק.
- אין picker, target substitution, WhatsApp automation או duplicate SMS.
- RecentDispatchGuard persistence fail-closed; כשל שמירה חוסם direct SMS באותו ניסיון.
- RecentDispatchGuard clock rollback fail-closed; `age < 0` נשאר guarded ולא נחשב expiry. guard שפג תוקף נחשב expired רק אם clear סינכרוני הצליח.
- process-resilient SMS callback מדווח retry-guard clear רק אם ה-clear הסינכרוני הצליח; כשל clear נשאר guarded ומדווח בנפרד.
- explicit resend אינו מוחק guard קודם; fresh guard persistence נדרש שוב לפני direct SMS.
- SecureStore fail-closed וכל fallback נשאר על אותו יעד.
- שינויי המעגל הפרטי transactional; כשל makePrimary/removeContact אינו מוצג כהצלחה.

**Exit:** one-press/security/contact/model-RED-readiness/calm-target-validation/canonical-target/duplicate-guard/clock-rollback/callback-evidence/transactional-mutation gates PASS.

## P2 — Home / Accessibility
- Home מינימלי ורמזור מרכזי; ללא flashing/pulse/auto-animation.
- RTL, Dark Mode, TalkBack, 130% font, touch targets גדולים.
- Theme/content config-first; שירותים לא-מאומתים quarantine.

**Exit:** Home/theme/org gates PASS.

## P3 — Static gates
- שער יחיד: `python3 tools/preflight_all.py`.
- כולל source/generated cleanliness, policy/store/privacy, SEND_SMS/Play, secure store, one-press, model-level RED readiness + calm-time canonical validation + extension/pause fail-closed + canonical phone target binding + frozen post-dispatch callback endpoint, duplicate-dispatch persistence + clock rollback fail-closed, truthful SMS receiver evidence, transactional private-circle feedback, provider/signing isolation, full-SHA binding, frozen-RC-only P4 provider binding, guarded local Windows/Android Studio P4 delegation עם fresh remote truth + Git-Bash validation + verified Python3, one-click reproducible + complete + immutable Codespaces publication, mandatory build-log publication, complete nonempty + internally consistent evidence on existing immutable artifact branch before idempotent PASS, hosted frozen-RC workflow gate, reproducible active failovers, proven pinned Android36/BuildTools36/JDK17 image, exact Build Tools 36.0.0, mandatory 16KB zipalign, byte-level unsigned AAB proof, Python hashlib, canonical final-output selection, Buddy DEFER gate, Android 16 UI ו-Play readiness.
- `check_phone_target_canonicalization.py` מחייב model-level RED filtering, calm setup validation לפני persistence, extension/pause/wait fail-closed, target קנוני אחד, direct-SMS callback snapshot עם אותו endpoint, ואוסר שמירת raw contact target ל-callback state.
- `check_failover_configs.py` מחייב active P4 providers להיות frozen-RC-only.
- `check_failover_reproducibility.py` מחייב frozen-RC mode + one-run reproducibility לכל active P4 provider.
- `check_local_windows_p4.py` מחייב local Windows build לבחור RC מ-fresh origin candidate, לקרוא את שני docs מתוך fetched commit, להשתמש ב-exact-RC detached worktree, לקבל רק Git-for-Windows/MSYS ולא WSL, לאמת Python3 אמיתי, לשמור signing isolation, Java17/Android36/BuildTools36, ללא auto-license acceptance, ולהאציל רק ל-build entrypoint הקנוני.
- `check_codespaces_artifact_contract.py` מחייב `BUILD_LOG.txt` ממקור `$DIST/build.log`, אוסר silent optional copy, ומחייב complete nonempty + content-consistent remote evidence verification במסלול idempotent.
- `check_hosted_rc_workflow.py` מחייב hosted P4 frozen-RC-only, pinned actions, same-run reproducibility, JDK17, canonical build ו-exact-SHA evidence, והוא חלק מ-`preflight_all.py`.
- `check_recent_dispatch_guard.py` מחייב clock rollback ו-expiry-clear failure fail-closed.
- `check_sms_receiver_evidence.py` מחייב checked clear result, truthful clear-success/clear-failure evidence ואוסר send/retry מתוך callback receiver.

**Exit:** PREFLIGHT PASS על exact source.

## P4 — APK + AAB
- build entrypoint יחיד: `bash ci/android_candidate_build.sh`.
- כל active provider מריץ קודם `ci/assert_provider_checkout.sh`.
- כל active P4 provider חייב `SOS_REQUIRE_FROZEN_RC=1`; moving candidate branch אסור במסלול P4.
- frozen provider checkout משתמש ב-full-SHA branch ששמו עצמו קושר ל-SHA.
- סדר: Local Windows/Android Studio worker אם זמין → Codespaces → GitHub-hosted-if-capacity → CircleCI → Buildkite → Codemagic → Appcircle → Semaphore → Buddy(DEFER) → provider אחר מתאים.
- Local Windows/Android Studio: `SOS_BUILD_LOCAL_WINDOWS.cmd` הוא one-click wrapper בלבד. הוא אינו בונה מתוך Studio Shmidt ואינו מזיז פרויקט פתוח; הוא עושה fresh fetch של ה-candidate כדי לקרוא את ה-live RC, מאמת remote full-SHA branch, יוצר worktree זמני של ה-RC המדויק, משתמש ב-SDK הקיים מ-Android Studio, מקבל רק Git Bash/MSYS, דורש executable Python 3 אמיתי, יוצר shims זמניים בלבד כדי לשמר את ה-build הקנוני cross-platform, ומעתיק success/failure evidence ל-`%USERPROFILE%\LO_MEHAKIM_SOS_OUTPUT\<FULL_SHA>`. אין Node.js dependency במסלול SOS זה.
- GitLab direct CI מול GitHub external private repo אינו חלק מהמסלול Free הפעיל.
- כל active provider דורש `SOS_VERIFY_REPRODUCIBLE=1` באותה ריצה.
- Linux container image קנוני: `ghcr.io/redmadrobot/android/android-sdk:36-ndk-26.2.11394342-20260805@sha256:5ba2f1b929d3792784c451ccf05ad48bcd2662d05110ef557d693148e570c6f7`.
- מקור ה-image מתעד JDK 17 + Android SDK 36 + Build Tools 36.0.0; Codespaces/CircleCI/Buildkite/Semaphore נעולים לאותו digest.
- Android bootstrap נשאר fail-closed fallback בלבד; אין קבלת רישיונות שקטה.
- Codespaces artifact branch immutable per full SHA; force-push אסור.
- Codespaces publication נפסל אם `build.log` חסר/ריק; published branch חייב לכלול `BUILD_LOG.txt`.
- אם artifact branch לאותו SHA כבר קיים, idempotent PASS מותר רק אחרי complete nonempty evidence check, binding ל-SHA הנכון, remote verification JSON + SHA256SUMS + build-log content consistency, reproducibility PASS והשוואת APK/AAB byte-for-byte ל-build המקומי המאומת.
- GitHub-hosted RC workflow מופעל מ-push של frozen RC; אם ה-job מסיים ללא steps/logs אין code signal ואין rerun עיוור.
- Build + shared verifier: Build Tools 36.0.0 exact; aapt2/apksigner/zipalign חובה.
- `ARTIFACT_VERIFICATION.json`: schemaVersion 3, buildToolsVersion=36.0.0, zipalign16k=PASS, aabSignatureState=UNSIGNED_VERIFIED, playUploadReady=false.
- Candidate AAB נפסל אם קיימים JAR signature entries תחת `META-INF`.
- publisher בוחר רק final canonical outputs, לא FIRST_BUILD.
- SHA256 = Python hashlib.
- אין כרטיס, paid trial, pay-as-you-go, public repo או privacy weakening.
- GitHub `runner_id=0/NULL` + no steps/logs = INFRASTRUCTURE/RUNNER, לא code failure.
- Floot native/VM ו-Replit אינם רשאים להפוך למסלול קנוני אם הם דורשים rewrite, wrapper או source-of-truth מתחרה.

**Exit:** reproducible APK+AAB, exact SHA, PASS, nonempty build log, identity/sdk/perms/signature/16KB/unsigned-AAB evidence.

## P5 — Emulator
- Launcher→Home; Home RED→QuickHelp; widget→QuickHelp; static shortcut→Home בלבד.
- RTL/Dark/130%/TalkBack בסיסי; permission/fallback smoke.
- אין SIM/carrier claim מתוך emulator.

## P6 — Real device / SIM
- Android אמיתי; single/dual/no-default SIM; SEND_SMS allow/deny; SMS success/failure/timeout; WhatsApp standard/business/absent; reboot/widget persistence; Android 15/16 ככל שנגיש.

**Exit:** physical acceptance evidence.

## P7 — Google Play
- applicationId `app.lomehakim.sos`; compile/target 36.
- signed AAB רק דרך protected signed-release path.
- SEND_SMS רק physical safety/emergency alerts ובהתאמה מלאה ל-disclosure/privacy/store/data safety/declaration.
- Play reject → no bypass; prepared-SMS fallback.

## P8 — handoff
- operator config/edit scripts; safety routing/permissions/storage אינם editable דרך Theme.
- repo נשאר private; הרשאות עתידיות מבוקרות.

## NO-STANDBY / NO-CLICK-BACK
אם builder חסום: עוברים לספק הבא באותה ריצה או מבצעים עבודה ישירה שמקדמת P1–P4. כל provider research מסתיים APPLY/REJECT/DEFER. אין feature צדדי לפני APK/AAB אלא אם הוא פותר blocker או release risk מהותי. אין להחזיר למיכאל בקשת לחיצה/בחירת CI/branch/tool כברירת מחדל; פעולה שלו היא מוצא אחרון בלבד אחרי שמוצו מסלולים אוטונומיים מחוברים והחינמיים.