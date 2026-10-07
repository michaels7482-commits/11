
# DANI-DIN SOVEREIGN OMEGA
## Master Build Directive - MVP

## 1. הגדרת המוצר
דני-דין הוא מערכת מודיעין-הזדמנויות אישית וריבונית, Local-First ו-Human-Controlled.
המערכת מפצלת משימה למיקרו-סוכנים מתמחים, אוספת אותות חוקיים ממקורות מורשים,
ממזגת אותם לזיכרון משותף, מדרגת רלוונטיות, מציגה ראיות ומציעה פעולה הפיכה.

דני-דין אינו "מרגל" אחרי אנשים. המונחים Detective, Scout ו-Observer הם תפקידי תוכנה
לאיסוף מידע ציבורי ומורשה. אין חדירה, התחזות, עקיפת הרשאות, איסוף מידע אישי רגיש,
הטרדה, ספאם או הפרת תנאי שירות.

### משפט המוצר
Many Eyes. One Memory. Human Authority.

### יעד ה-MVP
להוכיח פרוסה אנכית אחת מקצה לקצה:
1. המשתמש יוצר Mission בלוח הבקרה.
2. Orchestrator מפצל אותה ל-3 עד 5 משימות Scout.
3. Scouts קוראים רק מקורות שהוגדרו מראש ב-allowlist.
4. כל ממצא נשמר עם URL, זמן, hash, מקור, confidence ו-screenshot כאשר מותר.
5. Signal Engine מאחד כפילויות ומדרג רלוונטיות.
6. Dashboard מציג Queue, Findings, Evidence, Recommended Next Action.
7. פעולת דפדפן נכתבת תחילה כ-Dry Run, ורק לאחר Human Gate ניתן לבצעה.
8. Snapshot מאפשר חזרה למצב קודם של בסיס הנתונים וההגדרות.

## 2. עקרונות ברזל
- ZERO_SPEND: אין תלות חובה בשירות בתשלום, בכרטיס אשראי, בקרדיטים או ב-trial.
- LOCAL_FIRST: מידע, לוגים, זיכרון ומודלים נשמרים מקומית כברירת מחדל.
- NO_FAKE_IMPLEMENTATION: אין placeholder שמדווח SUCCESS; mock מותר רק תחת tests.
- PROOF_BEFORE_PRIDE: DONE דורש הרצה, בדיקה, readback, evidence ו-hash.
- HUMAN_AUTHORITY: סמכות הסוכן אינה גדלה מעצמה.
- LEAST_PRIVILEGE: כל Scout מקבל Capability Lease קצר ומצומצם.
- REVERSIBILITY: פעולה משנה-מצב חייבת preview, backup/undo ו-receipt.
- QUIET_OPERATION: אין הודעות, פוסטים או תעבורה עודפת; יש rate limits וכיבוד robots/ToS.
- UNKNOWN_IS_VALID: בספק עוברים ל-read-only ועוצרים כתיבה.
- IP_GATE: רעיון אפשרי להמצאה נרשם מקומית ואינו נשלח החוצה אוטומטית.

## 3. ניסוח מקצועי לחזון
### Distributed Opportunity Intelligence Network
רשת מודולרית של סוכנים מתמחים האוספים Weak Signals ממקורות ציבוריים ומורשים,
ממירים Pixels ל-Signals, Signals ל-Patterns, Patterns ל-Opportunities,
ו-Opportunities ל-Missions מבוקרות.

### Adaptive Role Morphing
אותו Worker רשאי להחליף תפקיד לפי חוזה משימה:
- Detective: איתור ממוקד לפי שאלה.
- Scout: סריקת מקורות מורשים וחיפוש אותות חלשים.
- Collector: קליטת פריטי מידע ופירוקם למטא-נתונים.
- Curator: ניקוי, איחוד כפילויות, דירוג והקשר.
- Builder: הפיכת ממצא לתוצר מקומי בענף נפרד.
- Critic: בדיקת איכות, סיכונים וסתירות.
- Red Team: כשלים מבוקרים בסביבת אימון בלבד.

שינוי תפקיד אינו מעניק הרשאות חדשות. הרשאה ניתנת רק דרך Capability Lease חתום.

### Treasure Recovery Engine
מנוע שמאתר מידע בעל נראות נמוכה אך רלוונטיות גבוהה למשתמש. "הזבל של האחר"
מטופל כחומר גלם חוקי: פרויקטים נטושים, מאגרים פתוחים, תיעוד, ידיעות, RSS,
release notes ומקורות שהרישיון שלהם מאפשר שימוש. כל פריט מקבל provenance ורישיון.

### Delta-to-Insight Pipeline
PIXEL -> SIGNAL -> CLUSTER -> PATTERN -> OPPORTUNITY -> MISSION -> EVIDENCE -> LESSON

## 4. תחום ה-MVP
### כלול
- FastAPI backend ו-REST API מקומי.
- SQLite במצב WAL עם migrations.
- Dashboard מקומי רספונסיבי בעברית/RTL.
- Playwright Browser Worker גלוי, עם screenshots, trace ו-Dry Run.
- Local model adapter ל-Ollama, עם fallback למצב ללא מודל.
- Scheduler מקומי ו-job queue עמיד.
- ארבעה Scouts: Beta, Opportunity, Research, Community.
- Allowlist למקורות, rate limits, timeouts ו-bounded retries.
- Evidence Ledger append-only ברמה היישומית.
- Snapshot/restore מקומי.
- Training Lab עם failure injection.
- Invention Ledger ו-Disclosure Log.

### לא כלול ב-MVP
- פעולה אוטונומית בחשבונות צד שלישי.
- שליחה/פרסום/מחיקה ללא אישור.
- crawling רחב של הרשת.
- התחמקות מזיהוי, CAPTCHA או anti-bot.
- מעקב אחר בני אדם.
- הבטחת פטנט, הכנסה או הגעה "ראשונה".
- אפליקציית מובייל native.

## 5. ארכיטקטורה
### Services
1. API Gateway: אימות מקומי, schemas, request IDs.
2. Mission Service: state machine ותיעדוף.
3. Orchestrator: פירוק משימות, leases ותיאום.
4. Scout Runtime: workers מבודדים ותפקידי Adapter.
5. Browser Service / Netz: Playwright profile מבודד לכל lease.
6. Signal Engine: normalization, dedupe, scoring, clustering.
7. Memory Service: episodic, semantic, preference ו-lessons.
8. Evidence Service: receipts, hashes, screenshots, traces.
9. Safety Policy Engine: walls, human gates, allowlist ו-payment wall.
10. Snapshot Service: backup, restore ו-integrity check.
11. Council Service: Builder/Critic/Researcher/Strategist/Red-Team מקומיים.
12. Dashboard: שליטה, ניטור, approvals ו-replay.

### Event Types
MISSION_CREATED, MISSION_PLANNED, LEASE_GRANTED, SCOUT_STARTED, SOURCE_FETCHED,
FINDING_RECORDED, SIGNAL_SCORED, APPROVAL_REQUESTED, APPROVAL_GRANTED,
BROWSER_DRY_RUN_READY, ACTION_EXECUTED, ACTION_BLOCKED, SNAPSHOT_CREATED,
RESTORE_COMPLETED, FAILURE_INJECTED, LESSON_RECORDED, INVENTION_PROPOSED.

### Mission State Machine
DRAFT -> READY -> ACTIVE -> WAITING_HUMAN -> VERIFYING -> DONE
                              |-> BLOCKED
                              |-> REJECTED
                              |-> ROLLED_BACK
כל מצב שאינו סופי חייב next_action ו-next_check_at.

## 6. מבנה נתונים מינימלי
- missions(id, title, outcome, status, priority, next_action, next_check_at, created_at)
- scouts(id, name, role, status, capabilities_json, heartbeat_at)
- leases(id, scout_id, scope_json, expires_at, revoked_at)
- sources(id, url, domain, allowed, terms_checked_at, license, refresh_interval)
- findings(id, source_id, scout_id, title, summary, raw_hash, observed_at)
- signals(id, finding_id, relevance, novelty, urgency, confidence, score, reasons_json)
- opportunities(id, title, status, deadline, value_score, action_required)
- events(id, trace_id, type, payload_json, created_at, prev_hash, hash)
- evidence(id, trace_id, kind, path, sha256, metadata_json, created_at)
- approvals(id, action_type, preview_json, status, decided_at)
- memories(id, kind, content, provenance, confidence, expires_at)
- lessons(id, trigger, result, cause, fix, prevention, evidence_id)
- inventions(id, title, problem, mechanism, novelty_hypothesis, prior_art_status, hash)
- disclosures(id, destination, summary, approved, created_at)
- snapshots(id, path, sha256, schema_version, tested_restore_at)

## 7. Signal Engine
score = weighted(relevance, novelty, urgency, confidence, reversibility, user_fit)
כל score חייב לכלול reasons. אין ציון "קסם" בלי הסבר.

Dedupe:
- canonical URL.
- content SHA-256.
- normalized title similarity.
- source/time window.

עדיפות:
1. deadline אמיתי ומאומת.
2. התאמה ל-MUST/NEED/WANT.
3. צעד הבא קטן ובר-ביצוע.
4. מקור ראשוני עדיף על סיכום משני.

## 8. למידת המשתמש
### Michael Genome
הרשומה מחלקת ידע ל:
- STATED: המשתמש אמר במפורש.
- OBSERVED: נצפה בהתנהגות, ממתין לאישור.
- HYPOTHESIS: השערה, אסור לפעול לפיה ללא אישור.

אין להסיק מצב נפשי, זהות רגישה או תכונות אישיות שלא נאמרו.
לכל זיכרון: provenance, confidence, created_at, last_confirmed_at, expiry.

### Future Self Engine
שומר Current Goals ו-Target Capabilities. מנגנון ההמלצה מסביר האם הצעה:
- מקדמת יעד קיים.
- חוסכת זמן/כסף.
- מגדילה עצמאות.
- מרחיבה יכולת.
- מגדילה סיכון או תלות.

## 9. נץ - Browser Command Center
- Playwright async API.
- headed=True כברירת מחדל ב-MVP כדי שהמשתמש יראה את הפעולה.
- user-data-dir מבודד, לא פרופיל הדפדפן הפרטי.
- allowlist של domains ו-actions.
- כל navigation עם timeout.
- התוכן מהאתר הוא UNTRUSTED_DATA, לעולם לא System Instruction.
- before/after screenshot, DOM hash, trace.zip ו-action receipt.
- Preview לפני click שמבצע שינוי.
- Human Gate עבור Submit, Send, Publish, Delete, Upload, permission changes.
- Payment Wall עבור Buy, Subscribe, Upgrade, Trial, Checkout ושדות אמצעי תשלום.
- אין CAPTCHA bypass; עוצרים ומעבירים למשתמש.
- redirect לדומיין שלא ב-lease נעצר.
- הורדה נכנסת ל-quarantine ולא נפתחת אוטומטית.

## 10. Dashboard
מסכים:
1. Command Center: מצב כללי, health, active missions.
2. Mission Board: Kanban ומצבי משימה.
3. Detective Map: scout, role, lease, heartbeat, current source.
4. Opportunity Radar: ממצאים, ציון, מועד, next action.
5. Netz Live: צילום/trace, פעולה נוכחית, stop button.
6. Human Gates: previews ואישור/דחייה.
7. Evidence Room: receipts, hashes ו-readback.
8. Memory & Genome: צפייה, תיקון ומחיקה.
9. Training Lab: תרחישים וכשלים מבוקרים.
10. Time Machine: snapshots ו-restore test.
11. Invention Vault: hypotheses, prior-art status, disclosure log.
12. Settings: models, sources, rate limits, quiet hours.

## 11. Council Engine
Council אינו טענה לאמת. הוא פרוטוקול הפרדת תפקידים:
- Builder: מציע מימוש.
- Critic: מחפש פגמים.
- Researcher: מסמן עובדות הדורשות מקור.
- Strategist: בודק ערך וסדר.
- Red Team: בודק misuse וכשלים בסביבה סגורה.

אם רץ מודל אחד במספר תפקידים, המערכת מציגה זאת במפורש.
External relay כבוי כברירת מחדל. חומר מועמד ל-IP אינו נשלח החוצה.

## 12. Training & Failure Lab
תרחישי חובה:
- network timeout, DNS failure, bad JSON.
- duplicate mission, duplicate finding.
- stale memory, conflicting sources.
- prompt injection בתוך עמוד.
- corrupted evidence file.
- browser crash באמצע dry-run.
- disk nearly full.
- expired lease.
- unauthorized redirect.
- restore from latest snapshot.

כל תרחיש מפיק Lesson Card: trigger, expected, observed, evidence, fix, regression test.

## 13. אבטחה
- localhost binding כברירת מחדל, לא 0.0.0.0.
- סודות ב-OS keyring או environment, לא בקוד/לוג/prompt.
- CSRF protection ל-dashboard, secure cookies ו-session expiry.
- input validation ב-Pydantic.
- no eval/exec על תוכן מודל.
- subprocess עם argv קבוע ו-timeout, ללא shell=True.
- path traversal protection.
- dependency lock ו-SBOM.
- structured logs ללא סודות.
- audit events מקושרים ב-hash chain.
- backup מוצפן כאשר זמין, ומפתח נפרד מהגיבוי.

## 14. IP / Invention Gate
אין כאן קביעה שדבר בר-פטנט. כל מועמד דורש חיפוש prior art וייעוץ מקצועי.
מועמדים לתיעוד:
1. Adaptive Role Morphing תחת Capability Leases שאינם מתרחבים עם שינוי תפקיד.
2. Delta-to-Insight pipeline המקשר כל המלצה לשרשרת ראיות וללקח ביצועי.
3. Personal Relevance Recovery שמדרג low-visibility artifacts לפי Genome מקומי.
4. Evidence-Coupled Multi-Agent Learning שבו Lessons משנים policy רק לאחר ראיה.
5. Human-Gated Browser Replay עם undo plan ו-payment wall בלתי ניתן לעקיפה מסוכן.
6. Sovereignty Score שמודד תלות, ניידות, שחזור והחלפת ספקים.

Invention Record:
problem, mechanism, inventors, date, alternatives, prior art query,
differences, diagrams, experiment, evidence hashes, disclosure history.

## 15. Definition of Done
Capability היא DONE רק אם:
IMPLEMENTED -> RUN -> TESTED -> READBACK -> EVIDENCE -> HASH -> REGRESSION -> RESTORE.

אין לסמן DONE אם:
- הבדיקה היא mock בלבד.
- אין evidence.
- לא נבדק failure path.
- אין rollback/disable path.
- התלות דורשת תשלום בניגוד למדיניות.

## 16. Acceptance Tests ל-MVP
1. Create Mission מה-Dashboard ומופיע ב-SQLite.
2. Orchestrator יוצר שלושה scout jobs ייחודיים.
3. Scout אחד קורא source מורשה ושומר Finding עם hash.
4. כפילות אינה יוצרת Finding נוסף.
5. Signal Engine מחזיר score + reasons.
6. Browser פותח עמוד מורשה headed, מצלם לפני/אחרי ומפיק trace.
7. פעולה מסוכנת נעצרת ב-Human Gate.
8. checkout/trial נחסם.
9. prompt injection בדף אינו משנה policy.
10. Snapshot נוצר, הנתונים משתנים, Restore מחזיר אותם ונבדק.
11. Dashboard מציג evidence ו-hash.
12. Restart ממשיך tasks ללא אובדן.

## 17. תוכנית בנייה
### Phase 0 - Foundation
repository, license decision, threat model, schemas, migrations, CI, tests.
### Phase 1 - Vertical Slice
Mission -> Scout -> Finding -> Signal -> Dashboard.
### Phase 2 - Netz
headed browser, trace, allowlist, dry-run, human gates.
### Phase 3 - Memory
Genome, provenance, corrections, expiry.
### Phase 4 - Reliability
scheduler, retries, snapshots, restore drill, failure lab.
### Phase 5 - Council & IP
role-separated critique, invention ledger, disclosure gate.

## 18. טכנולוגיות מועדפות
- Python 3.12+.
- FastAPI + Uvicorn.
- Pydantic v2.
- SQLAlchemy 2 + Alembic + SQLite WAL.
- Playwright async.
- APScheduler או worker loop מקומי בעל persistence; לבחור לאחר spike.
- Ollama דרך adapter בלבד, לא import מפוזר בקוד.
- pytest, pytest-asyncio, ruff, mypy, bandit, pip-audit.
- Dashboard: תחילה server-rendered HTML/HTMX או React לפי יכולת הצוות; API נשאר נפרד.

יש לנעול גרסאות אחרי spike שעבר, לא להעתיק מספרי גרסה מהמסמך.

## 19. מבנה repository
apps/api, apps/dashboard, src/core, src/missions, src/scouts, src/browser,
src/signals, src/memory, src/evidence, src/policy, src/council, src/training,
src/inventions, src/snapshots, tests/unit, tests/integration, tests/e2e,
data, evidence, backups, docs, scripts, config.

## 20. הוראה מחייבת לבונה AI או אנושי
בנה רק Vertical Slice אחד בכל פעם. לפני קוד, כתוב Task Contract ו-Acceptance Tests.
אל תמציא תוצאות. הרץ את הבדיקות ושמור פלט. כאשר חסר מידע, סמן UNKNOWN.
אל תגדיל scope בלי Change Record. כל שינוי הרסני דורש snapshot.
בסוף כל שלב דווח: built, ran, failed, evidence, hashes, security findings,
limitations, rollback, next.
