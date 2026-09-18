# SOS — שיטת זרועות חיבור → יישום → בנייה → אימות

עודכן: 15.09.2026

מטרת המסמך: להפוך מחקר, החלטות, חיבורי כלים, שינויים בקוד, הקפאת RC, בנייה, QA והעברה ל-P5/P6 למערכת ביצוע אחת. זהו Control Plane ניהולי; הוא אינו מחליף את קוד המוצר או את חוזי ה-P4 הקנוניים.

## 0. חוק על — ROOT MANAGER

מנהלת-העל מחזיקה Outcome יחיד: `safe exact RC -> verified APK+AAB -> independent P4 PASS -> same APK P5 -> same APK P6`.

כל ריצה מתחילה ב-RECONCILIATION ומסתיימת ב-CLOSURE/HANDOFF. אין STANDBY.

חוקים קשיחים:
- Evidence before claims.
- Root cause before mutation.
- RC/runtime אינו משתנה כדי להסתיר כשל תשתית.
- Artifact ישן לעולם אינו מקודם ל-RC חדש.
- אין כרטיס אשראי, PAYG, paid trial, public repo, weakening של signing/gates או architecture spoofing.
- owner יחיד לכל gap, write target יחיד, DoD יחיד.
- כל זרוע מסיימת ב-`PASS`, `FAIL`, `REJECT`, `DUPLICATE`, `DEFER(trigger)` או `HANDOFF`; אין מצב `WAITING` ללא פעולה חלופית.
- Research שאינו משנה החלטה אינו פותח זרוע.
- Implementation שאינו מחובר ל-gate/test/evidence אינו מתקבל.

## 1. State Machine קנוני

`RESEARCH -> DECISION -> CONNECT -> IMPLEMENT -> VERIFY_STATIC -> FREEZE_RC -> EXECUTE_BUILD -> VERIFY_ARTIFACT -> P4 -> P5 -> P6`

מעבר קדימה מותר רק עם evidence מהשלב הקודם. כשל מחזיר לזרוע המדויקת שאחראית לשורש הכשל, לא להתחלה ולא ל-provider hopping.

## 2. זרוע A — TRUTH / LINEAGE / RC SAFETY

**Owner:** Source-of-Truth Manager.

**תפקיד:** לקבוע מה בכלל מותר לבנות.

קלט:
- candidate HEAD טרי;
- `docs/EXECUTION_PRIORITY.md`;
- `docs/SOS_RELEASE_TRUTH_HE.md`;
- live RC refs;
- Issue #11;
- runtime safety deltas.

Gate A0 — RECONCILIATION:
- כל המקורות מסכימים על state אחד;
- stale RC/artifact מסומן SUPERSEDED/REJECTED;
- UNKNOWN נכשל סגור.

Gate A1 — RC ELIGIBILITY:
- candidate כולל את כל safety mechanisms שהוגדרו על בסיס המחקר וה-Red Team;
- `python3 tools/preflight_all.py` עובר לפני הקפאה;
- אין dirty worktree/provenance gap;
- RC name משתמש ב-full SHA כאשר חוזה הקפאת ה-RC דורש זאת;
- immutable ref -> exact SHA -> exact tree.

פלט:
- `FROZEN_ACCEPTED` עם ref/SHA/tree; או
- `REFREEZE_REQUIRED` + סיבה מאומתת.

**מצב נוכחי:** `81af875c04ef0e4342820c6f9415ee8ec52c1f3b` הוא `RC_REJECTED / REFREEZE_REQUIRED`. בבדיקה ישירה של ref זה אין `RecentDispatchGuard.java` ואין `PhoneTargetCanonicalizer.java`, בעוד שב-candidate הנוכחי קיימים מנגנוני duplicate guard ו-phone target canonicalization. לכן אסור למסור את 81af875 לזרוע Build כ-P4 candidate.

## 3. זרוע B — CONNECTION / INTEGRATION

**Owner:** Integration Manager.

**תפקיד:** לחבר את כל המסלולים למקור אמת ול-build contract אחד, בלי forks לוגיים.

אחריות:
- `ci/android_candidate_build.sh` נשאר build implementation הקנוני;
- Local Windows / self-hosted / Codespaces / provider adapters הם executors בלבד;
- כל adapter חייב לאמת exact SHA, signing isolation, clean source ו-reproducibility requirement;
- P5/P6 מקבלים artifact binding, לא בונים מחדש;
- provider חדש נכנס רק אחרי Value Gate.

Gate B:
- no duplicated build logic;
- no competing SoT;
- no moving branch used as release evidence;
- same RC identity עובר בין כל adapters.

פלט: `CONNECTED` או `REJECT_PROVIDER/ADAPTER`.

## 4. זרוע C — IMPLEMENTATION

**Owner:** Product/Controller Implementation Manager לפי סוג השינוי.

**תפקיד:** להפוך finding ל-code/config/test ממשי בלבד כאשר finding מחייב זאת.

חוקי ביצוע:
1. finding -> failure mode;
2. test/oracle שמוכיח את הבעיה;
3. שינוי מינימלי;
4. regression/static gate;
5. independent review;
6. handoff ל-Truth arm לשאלת RC חדש.

אסור:
- cleanup ארכיטקטוני ללא סיכון/ערך מוכח;
- mutation של runtime כדי לפתור quota/resource failure;
- שינוי מוצר מתוך provider-specific workaround.

**Safety mechanisms שכבר קיימים ב-candidate וצריכים להישמר:**
- `RecentDispatchGuard`: elapsedRealtime + BOOT_COUNT, חלון 45s, fail-closed;
- `PhoneTargetCanonicalizer`: canonical endpoint, trunk-zero/extension/ambiguity fail-closed;
- exact-target continuity across SMS/WhatsApp/dialer;
- background SMS callback אינו רשאי ליצור retry או לנקות guard בניגוד לחוזה;
- installed WhatsApp/Business בלבד נספר כהצלחת handoff אוטומטי.

## 5. זרוע D — BUILD FACTORY / EXECUTOR

**Owner:** Build Execution Manager.

**תפקיד:** לקחת רק `FROZEN_ACCEPTED` ולהחזיר real APK+AAB + evidence.

Routing לפי Value Gate:
1. genuine local Windows x86_64 exact-RC;
2. trusted GitHub self-hosted Windows אם runner allocated בפועל;
3. Codespaces exact-RC;
4. already-authorized provider-neutral path אם private/free/no-card ומתאים לחוזה;
5. provider חדש רק אם מסוגל לשנות החלטה.

כשלי תשתית אינם code failure:
- `runner_id=0/null`, `steps=[]`, no logs -> `RUNNER_UNALLOCATED/INFRA`;
- memory/resource kill -> `RESOURCE_INSUFFICIENT`;
- provider quota -> `PROVIDER_QUOTA`.

**Railway:** `REJECTED_RESOURCE_1GB`; אין retry בלי שינוי מהותי במשאבים.
**Floot ARM64:** diagnostic only; לא P4.

Gate D:
- exact source SHA;
- same-run reproducibility;
- nonempty APK+AAB;
- build.log;
- hashes;
- no signing secrets.

## 6. זרוע E — QA / EVIDENCE / RED TEAM

**Owner:** Independent Verification Manager.

**תפקיד:** להוכיח שהתוצר הוא מה שאנחנו טוענים — לא רק שה-build exit code היה 0.

P4 evidence contract:
- `result=PASS`;
- `REPRODUCIBILITY_PASS=1`;
- APK+AAB SHA256 bindings;
- package/version/minSdk/targetSdk/permissions;
- exact Build Tools 36.0.0;
- APK signature evidence;
- no unexpected `.so`;
- 16KB zip alignment PASS;
- `ARTIFACT_VERIFICATION.json` schemaVersion 3;
- AAB `UNSIGNED_VERIFIED`;
- `playUploadReady=false`;
- independent retrieval verification.

Red Team rejects:
- old artifact;
- wrong SHA;
- moving branch;
- partial receipt;
- provider text as PASS;
- static gates as P4 PASS;
- evidence produced by a different APK/AAB.

## 7. זרוע F — FAILOVER / INFRA / TOOLCHAIN

**Owner:** Infrastructure Manager.

**תפקיד:** לסגור blocker של executor בלי לגעת במוצר.

לכל blocker:
- classify: PRODUCT / TOOLCHAIN / PROVIDER-INFRA / SECURITY / UNKNOWN;
- אם PRODUCT -> handoff C;
- TOOLCHAIN -> repair executor/toolchain then retry minimum affected gate;
- PROVIDER/INFRA -> close lane and route next Value-Gated lane;
- SECURITY -> fail closed + handoff A/C/E;
- UNKNOWN -> fail closed + evidence gathering.

אין blind retry. אין retry לאותו lane בלי delta שמסוגל לשנות תוצאה.

## 8. זרוע G — P5 / P6 SAME-ARTIFACT CHAIN

**Owner:** Acceptance Manager.

P5 רק אחרי independent P4 PASS:
- `ci/p5_gate_from_p4.sh`;
- same P4 APK SHA verified;
- emulator/UI/accessibility/fallback testing;
- `real_sms_sent=false`.

P6 רק אחרי P5 PASS:
- `ci/p5_to_p6_handoff.sh` -> `ci/p6_physical_from_p5.sh`;
- receipt/result/p5Pass/APK SHA verified לפני adb;
- exactly one authorized non-emulator Android;
- SIM READY;
- install/launch;
- carrier/SMS acceptance.

P5/P6 לעולם אינם rebuild.

## 9. זרוע H — JANITORIAL / CONTINUITY / SYNC

**Owner:** Continuity Manager.

בכל cycle:
- סגירת DUPLICATE/STALE owners;
- תיוג old RC/artifacts כ-SUPERSEDED בלי למחוק history;
- meaningful delta -> Issue #11 first;
- mirror ל-Drive handoff רק כ-transport/continuity, לא source authority;
- read-back verification אחרי כל write;
- אין שתי אוטומציות שעושות אותו DoD.

## 10. Handoff Contract בין זרועות

כל handoff חייב לכלול בדיוק:
- `FROM_ARM`;
- `TO_ARM`;
- `STATE`;
- `SOURCE_SHA/ARTIFACT_SHA` אם קיים;
- `EVIDENCE`;
- `GATE_PASSED`;
- `BLOCKER_CLASS` אם נכשל;
- `NEXT_EXECUTABLE_ACTION` אחד;
- `DO_NOT_REPEAT` עבור lanes/ניסויים שכבר נסגרו.

בלי כל השדות — אין promotion.

## 11. סדר העבודה הנוכחי

1. **A — ACTIVE/BLOCKING:** 81af875 rejected; צריך להוכיח candidate freeze eligibility ולייצר full-SHA RC חדש.
2. **C — PREPARED:** safety implementation קיים ב-candidate; שינוי נוסף רק אם preflight/Red Team חושף gap חדש.
3. **B — PREPARED:** build adapters נשארים executors בלבד; אין build עד `FROZEN_ACCEPTED`.
4. **E — ACTIVE:** preflight + independent RC eligibility review לפני freeze; לאחר build עובר ל-artifact verification.
5. **D/F — BLOCKED_BY_A but READY:** executor acquisition נשמר מוכן; Railway סגור, no blind retry.
6. **G — PRESTAGED:** P5/P6 נעולים ל-same artifact וממתינים ל-P4 אמיתי בלבד.
7. **H — ACTIVE:** Issue #11, automation, truth docs ו-handoff חייבים להישאר מסונכרנים למצב `REFREEZE_REQUIRED` עד יצירת RC חדש.

## 12. Definition of Done

יום העבודה אינו "נגמר" כאשר יש מחקר או build attempt. הוא נסגר רק כאשר אחד מהבאים קרה עם evidence:
- gap נסגר;
- blocker סווג ו-lane נסגר/הועבר;
- RC חדש הוקפא והוכח;
- build executed והפיק PASS/FAIL אמיתי;
- artifact עבר verification;
- P4/P5/P6 קודמו לפי אותו artifact;
- או נמצאה פעולה יחידה שבאמת מחייבת owner/physical authorization לאחר מיצוי המסלולים האוטונומיים.

<!-- P4 source-build heartbeat: 2026-09-18T16:27+03; product RC unchanged 82e39d0bb7e064186e1a7609c0374f0527f2305b -->
