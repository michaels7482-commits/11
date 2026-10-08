# 🚨 V101 — מסירת ביצוע ל־Codex: אבטחה, שחזור, הפעלה מחדש ועצמאות מקומית
**תאריך:** 08.10.2026 | **מצב:** P0 / PARTIALLY_VERIFIED / INSTALL_BLOCKED
**בעלים:** Michael Shmidt — האדם היחיד המאשר מחיקה, שינוי מערכת בלתי הפיך, אתחול, תשלום או חיבור חדש.
**מסמך זה הוא חוזה ביצוע בענף מבודד ולא אישור לפריסה.**

## מפת זהויות ומקורות — אין להתחיל מחדש
- מאגר קוד פרטי קנוני: \`michaels7482-commits/11\`.
- Issue מעקב ואימות: \`#37\` במאגר זה, כולל ממצאי הביקורת. קוד עבודה נוכחי: \`audit/v101-preflight-hardening-20261008\`, מבוסס על \`fix/v101-windows-autostart-cutover-20261008\`.
- מנהל המשימות האחד: [SHMIDT V101 LIVE](https://docs.google.com/spreadsheets/d/1QbptN7Y63Fr5CM8DhBu43-o93KZ_SQF5oEpKEQSwWLI/edit), \`OPEN QUEUE\`, \`Receipts\`, \`מסמכי חזון — קבוע\`, \`מפרט לכל משימה — קבוע\`. לא לפתוח Root/Sheet חדש.
- מחשב **לפטופ**: ASUS TUF Gaming A16 FA608WV; RDC ID \`16198b2c-5e90-450e-9355-380f6f21ee42\`. Alias תפעולי "לפטופ"; אין לשנות Windows hostname.
- מחשב **נייח**: מכונה המכונה "מיכאל-חיים"; RDC ID \`6aff93e2-4252-4848-a06e-03e2713e620f\`. הוא תחנת גיבוי/חילוץ; לא אתר התקנה ראשי עד אחרי אישור הלפטופ.
- OWNER: לא לגעת ב-Chrome האישי, הטאבים המוצמדים, קבצי תמונות/מדיה אישיים, רפואי/משפטי, הקלטות קול, עותקי גיבוי, זיכרונות ומסמכי פרויקטים. אין לשחרר אישורים לעצמך.
- משתמש מעדיף Local-first, RTL עברית, ZERO_SPEND למעט מנוי RDC שכבר רכש בנפרד; **אין רכישות או API בעלויות נוספות**.

## מסקנות בדיקה חיה — ראיות ולא תחושות
1. ערוץ Desktop Commander חזר להגיב לפקודות PowerShell לקריאה בלבד בשני המחשבים; **זה אינו אומר שקודקס עצמו מחובר דרך MCP**. \`codex.exe\` לא נמצא ב-PATH בשני המחשבים, Git ו-Python כן.
2. Microsoft Defender מציג אנטי־וירוס, Real-time ו-Tamper protection פעילים בשני המחשבים. יש זיהויי איום *היסטוריים* (כולל ClickFix בלפטופ ו-Wacatac/Keygen בנייח); אין הרשאה להסיק שהמערכת נקייה או נגועה. אירועי 5007 נצפו; המדגם הצביע בעיקר על נתיבי תצורה \`Features\`/\`EcsConfigs\`/\`CoreService\`. דרוש סקר מבוסס מזהי תהליך, אירוע וזמן; אין להמציא Attribution.
3. שמונה משימות Windows ישנות הושבתו **רק להפעלות עתידיות**, אחרי \`Export-ScheduledTask\`, גיבוי XML עם SHA-256 וקריאה חוזרת של \`Disabled\`. ארבע בלפטופ: \`SHMIDT_AI_BRIDGE_CAPTURE\`, \`SHMIDT_Quiet_Backup_2h\`, \`SHMIDT_Quiet_Guardian_15min\`, \`SHMIDT_Quiet_Night_0230\`; ארבע בנייח: \`DANI_DIN_Supreme_Doctor_15min\`, \`SHMIDT_Quiet_Backup_2h\`, \`SHMIDT_Quiet_Guardian_15min\`, \`SHMIDT_STUDIO_S22_REHEARSAL_20261002\`. הקבצים והמשימות לא נמחקו; לא להחזירן אוטומטית ללא בדיקת מה שהן מריצות.
4. \`HILA_DANIDIN_Daily_Backup\` בנייח נשארה פעילה. גיבוי יומי מתאריך \`2026-10-07_232002\` בתיקיית \`D:\מיכאל חדש\מערכת וכלי עבודה\גיבויים\HILA_DANIDIN_DAILY\`: מניפסט **87/87 קבצים**, **כל 87 SHA-256 אומתו בפועל**, 0 חסרים, 0 שגיאות, סך \`1,478,189 bytes\`. **הגיבוי קטן וכולל רק תחום מוגדר; אינו כול התוכן האישי ואינו הוכחת שחזור**, ואין הוכחת עותק בלתי תלוי בדיסק D.
5. \`%LOCALAPPDATA%\DaniDinV101\` **לא קיים בלפטופ**. בנייח יש פריסות ישנות ב-\`C:\SOS_RUNTIME\`; שירותים 7475/7476 לא האזינו בזמן הבדיקה. לא להכריז מנוע פעיל.
6. Tampermonkey \`5.5.0\` נמצא ב-\`Edge/Default\` **בשני** המחשבים, ID \`iikmkjmpaadaobahmlepeloendndfphd\` ומנגנון עדכון Edge. האתר \`tampermonkey.net\` הוא האתר הרשמי, אבל קוד ה-Userscripts/הרשאות/URL updates טרם עבר audit. אין להסיר או לאשר בטיחות מלאה בלי ייצוא/בדיקה.
7. קוד \`SETUP_WINDOWS.ps1\` ו-\`connection/INSTALL_AND_CONNECT.ps1\` בענף התיקון כולל מנגנון \`WindowsTaskCutover.ps1\` והגנות חלקיות. עדיין חסר גיבוי SQLite עקבי, בדיקת שחזור, bind ל-hardware+SID+source hash, סריקת reparse מלאה, בדיקת persistent start post-login ו-QC אמיתי על Windows.
8. קיים P0 נפרד להצלת **5 GitHub Codespaces** לפני 12–13 באוקטובר, מהם 2 עם unpushed changes. GitHub remote commits בלבד **אינם** גיבוי לשינויים שלא נדחפו/קבצים untracked; אין למחוק Codespace עד הוכחת export.

## בחירת מודל וחיסכון בתקציב
- לביצוע התיקון המקצועי: **GPT-5.6 Terra, Medium**.
- ללינט, מבחנים, inventory, דו"חות ממוקדים: **GPT-5.6 Luna, Low** אם זמין. אין להריץ 5 סוכנים יקרים על אותו input ואין \`xhigh\` כברירת מחדל.
- אם אחרי two independent regression failures דרושה הכרעה מורכבת, זמנית \`Terra High\`, וחזרה ל-Medium אחרי חידוד.
- לעבודה מקומית Codex: \`Ask for approval\`, sandbox \`workspace-write\`, approvals \`on-request\`. לא \`Full access\`, לא \`dangerously-bypass-approvals-and-sandbox\`. **Codex local אינו מתחבר אוטומטית ל-RDC שבחשבון ChatGPT**: יש לבדוק MCP ישירות באפליקציה/CLI; אין להניח שקיים.
- לפני כל סשן קודקס: \`/status\` לבדיקת מכסה, ענף עדכני, חבילת context זו. להשתמש במינימום קרדיטים; לעבוד משימה אחת, output קצר + diff/tests/receipt במקום שיחות חקירה חוזרות.

## ביצוע — סדר מחייב לפי שיטה מוכחת
### Gate 0 — עקיבות מקור ואבטחת סביבת העבודה (ללא שינוי מחשבים)
- לקרוא \`AGENTS.md\`, \`docs/V101_COPILOT_PEER_REVIEW_BRIEF_HE_20261008.md\`, \`SETUP_WINDOWS.ps1\`, \`connection/INSTALL_AND_CONNECT.ps1\`, \`scripts/WindowsTaskCutover.ps1\`, \`scripts/WindowsReadOnlyAudit.ps1\`, \`connection/gateway.py\`, ומימוש SQLite.
- לא לשכתב את כל המנוע/לבנות repo מתחרה. לעבוד **רק בענף audit**; ליצור Commit קטן ומבחן per fix; למשימות בלתי תלויות להשתמש ב-subtask comments ולא בסוכנים שדורשים אשראי.
- להשיג SAST 35 Medium/Low findings עם file:line/version/rule; להשוות false positives, 1:1 to fix/test. סכנות המתקין קודמות להערות סגנון.
- לא להריץ קוד לא מאומת או קובץ ZIP/EXE היסטורי, אפילו אם מגיע מגיט/Drive, ללא hash+signature+permission review. Supply-chain: pin packages, no ad-hoc download, no AUTO_UPDATE without gate.

### Gate 1 — גיבוי בעל עקיבות לפני כל פעולה
- ליצור \`scripts/Backup-V101Snapshot.ps1\` או \`tools/backup_v101.py\` **באופן שאינו מוחק מקור**: מבנה \`snapshots/<UTC>-<nonce>/\` עם \`manifest.json\` של source path, user SID/device alias, created UTC, kind, length, SHA-256 ומקור Git SHA, signature provenance, README restore.
- SQLite WAL: להשתמש ב-\`sqlite3.Connection.backup()\` על DB חי למסד חדש זמני, ולא \`Copy-Item database.db\` בלבד. \`PRAGMA integrity_check\` על העותק; \`foreign_key_check\`; להפריד תוקף schema מול תוקף נתונים; העברה אטומית רק של הגיבוי החדש בתוך אותה מערכת קבצים (no overwrite), snapshot immutable/append-only. אם DB חסר — fail/mark \`NO_DB\` בלי להמציא הצלחה.
- לשמור Scheduled Task XML (כולל owner/trigger/action/ACL ככל שניתן), receipts, config, secrets **רק מוצפן, לא ב-Drive/GitHub**, history references, hashes, environment requirements (לא שמירת טוקנים ב־JSON/log). להכין עותק בלתי תלוי מהכונן כאשר יהיה יעד מאובטח מורשה, לא להסיק redundancy מהעתקה באותו D.
- בדיקת \`VERIFY_ALL\`: כל הקבצים, כל SHA, יחס path absolute מול root ואיסור traversal/reparse, מפת בעיות. לעשות restore לתיקיית TEMP **מבודדת של עותק הבדיקה**, בלי לדרוס DB/Tasks פעילים. בדוק מבחן rollback מלא לפחות פעמיים: corrupt receipt / fail after task registration.
- נוהל snapshot נכשל: \`BLOCK_INSTALL\`, ללא staging, ללא מחיקות/cleanups/rotation.

### Gate 2 — Windows installer deterministic+rollback
- \`--audit-only\` חייב לא לכתוב, לא לפתוח דפדפן, לא ליצור משימה, לא להריץ Winget, ולא לשנות Defender. \`WindowsReadOnlyAudit.ps1\` הוא בסיס, לא אישור בטיחות.
- \`PREPARE\` מקבע hash של source, signed/expected artifact, manifest of dependencies, safe path chain + symlink/reparse detection גם בהורים, disk/memory, windows build & SID, computer role. Fail-closed unknown.
- \`STAGE\` לתיקיית גרסה UUID חדשה, לא למיקום פעיל. \`VERIFY\` integrity/sig/exact Python env, no package install without approval; clean VM mandatory. \`COMMIT\` scheduled task only after snapshot verified and owner matches; old task mismatch → REVIEW, never silently reuse.
- Verify startup \`ExpectedExecutable\`+\`Arguments\`+\`WorkingDirectory\`+\`TaskPath\`+\`Principal SID\`+\`Trigger\`+\`actual process PID/path/hash\`. No unverified status \`LOCAL_SETUP_PASS\` at autostart. Separate receipts \`SOURCE_TEST_PASS\`, \`VM_WINDOWS_PASS\`, \`HOST_STAGED\`, \`RUNTIME_PASS\`, \`AUTOSTART_PASS\`, \`AFTER_LOGIN_PASS\`, \`RESTORE_PASS\`, \`ENDPOINT_SECURITY_REVIEWED\`.
- Old tasks: never resume \`SHMIDT_Quiet_*\`/Doctor by guessing. New scheduler must **not** delete logs, TEMP, personal files, Chrome tabs, Windows images, photos, other projects, even if past script did.
- Secure gateway: loopback \`127.0.0.1\`, no broad CORS/external binding, rotating scoped capabilities, authentication, unknown process at 7475/7476 => FAIL without kill. Browser remains off; any test UI only newly owned Edge work profile, never Chrome user's existing tabs.

### Gate 3 — Security checks: read-only first
- Protect history of Microsoft Defender: history event IDs 1116/1117/1118,5007,2030; current \`Get-MpComputerStatus\`, \`Get-MpThreat\`, \`Get-MpThreatDetection\`, policies and exclusions; user requested strong malware scan, not claim clean from historical inactivity. SAST ≠ EDR.
- Tampermonkey: export list of Userscripts metadata **without executing**: IDs, @match, @grant, @require URLs, automatic updates, install times, SHA. No raw private scripts to third-party, no execution, no installation/removal without recorded owner gate. Evaluate \`chrome-extension\` and \`edge-extension\` only within authorized account.
- Enumerate task persistence, services, Run/RunOnce, Startup folders, WMI subscriptions, outbound network ports, unsigned recent executables, scheduled scripts; hash and sign-check, compare allow-list. Flag unknown not delete. Avoid auto-ratchet to broad "everything malicious".
- Defender Full Scan only once safeguards/gate permit (scans can quarantine files; snapshot first). Defender Offline requires deliberate **reboot** + BitLocker/WinRE preflight and OWNER gate. Do not auto-reboot; preserve Windows Security logs/BitLocker recovery key offline.
- Cross-system cadence after recovery: daily light inventory and quick policy diff, weekly verified security scan & startup diff, monthly review of exclusions, offline restore drill with versioned snapshots, threat intelligence and patch window. All recurring tasks must go through **existing** V101 automations or one OS scheduler with owner-bound lease and receipts, not new competing masters.

### Gate 4 — 3-level restore + independent local-first archive
1. Application rollback: last-known-good app dir without replacing data; exact task XML restore if actor SID/action correct, only after permission.
2. Data restore: SQLite from online snapshot + JSON/receipt/config in isolated sandbox, deterministic migration+schema+CRC/SHA proof, then transactional swap after approved gate.
3. Disaster recovery: independent encrypted external/offline copy; rebuild Windows/host **only last resort** after complete backups, passwords, BitLocker keys, signed software inventory, and OWNER approval. No blanket reset, no delete.
4. Source archive: \`git bundle create <private-archive>.bundle --all\`, \`git bundle verify\`, copy to 2 physically independent local locations, test clone, with file hashes. IMPORTANT: git bundle covers committed refs **not** uncommitted and untracked; enumerate \`git status --porcelain -uall\`, preserve binary patches/working dirs in encrypted local backup, never upload secrets. \`git clone --mirror\` may be a second local copy but not a backup of working-tree changes. Keep GitHub primary remote optionally; fallback local-first.
5. Project docs/Sheets: maintain export in locally encrypted partition as read-only appendix, preserve stable Drive ID and GitHub sha + hash. Sync writes replay-idempotent with durable ledger and merge gate. Confidential photos/health/voice stay private by default. No dependency on single SaaS, no dependency on one disk.

### Gate 5 — production rollout, only after gates 0–4 pass
- First **לפטופ only** in isolated, explicit target/workspace: staging without autostart. Never infer green from command start. Compare pristine VM proof; run smoke for restore, no-backup scenario, duplicate task, malicious symlink, wrong hardware/user, stale port, wrong token, broken receipt, network loss, offline, disk full, sandbox escape, Chromium owner profile, task logon failure, 30-day continuity.
- After Windows laptop source+security+restore readback PASS → explicit approval to switch one task with rollback. After separate post-login proof → 24h controlled runtime (no destructive jobs).
- נייח stays backup/recovery reserve during laptop test. Only then approved, staggered second host stage, never simultaneous first install.
- Samsung S22 and Hisense TV remain separate projects/acceptance; no claim deployment based on Windows/Linux green.

## Acceptance and gates: exact definition
A claim "V101 OPERATIONAL" requires version and signed artifact hash; SOURCE_PASS; VM_WINDOWS_PASS; 87-file backup is **only current sample domain**, PLUS all critical future data backups; SQLite online+restore pass; malware risk reviewed; tasks with owner/path/hash readback; gateway identity proof; laptop autostart/logon and 24h proof; rollback; no data loss; receipt in live sheet; a peer red-team pass. The prior 470/474 Linux/static tests alone **cannot** satisfy these.
If any criterion absent: report **BLOCKED with machine, exact test, receipt, next safe action**, not DONE.

## Codex mission / immediate deliverable
**Now** continue this exact branch (do not fork a new competing root). Implement small isolated diffs in this order:
A. inventory and executable tests of \`WindowsReadOnlyAudit.ps1\` (Windows PowerShell 5.1, no mutation).
B. atomic SQLite backup + full manifest verifier + isolated restore drill with synthetic fixtures, corrupted WAL, missing DB, path traversal, locked DB, damaged manifest.
C. fail-closed installer before ANY \`New-Item\` state mutation; reparse/junction parent checks; SID/host binding; safe UTF-8 BOMless receipts.
D. deterministic autostart switch + rollback tests; never blind restart/kill, no browser launch, no auto WinGet.
E. Codex or peer code review and exact evidence.
Report in **Hebrew** at each gate only: commit SHA, test command, test PASS/FAIL, evidence artifact SHA, pending/blocked, smallest next action. Do not call owner until real Human Gate.

## Required first 3 deliverables
1. \`docs/V101_SECURITY_GATES_HE.md\` — live acceptance matrix mapped to issue #37 and source.
2. \`tools/backup_v101.py\` and \`tests/test_backup_v101.py\` — local-only verified SQLite backups, negative regression suite and restore drill (never touch real DB by default).
3. \`tests/test_windows_installer_contract.py\` + smoke via PowerShell 5.1 in a safe VM — fail-closed task/owner/port test evidence. Never mark production green based solely on a local script.

**Human Gate only**: payment, interactive auth, changing Windows hostname, network-sensitive credentials, install onto owner's hosts, enabling/disabling protection, reboot/Offline Defender, deleting/quarantining personal content, sharing data, external publication. Everything else safe can proceed with no further prompting if authorized workspace tool is actually connected.
