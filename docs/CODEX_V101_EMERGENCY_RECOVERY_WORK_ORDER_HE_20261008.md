# 🚨 פקודת ביצוע לקודקס — אבטחה, גיבוי, שחזור והחזרת HILA × DANI-DIN V101
תאריך 08.10.2026 | בעלים: Michael Shmidt | עדיפות P0
המסמך מיועד לקודקס. מדובר בהוראת ביצוע ולא בהמלצה כללית. אין לטעון שהושלמו בדיקות שטרם הורצו.

## זהות, מקורות וקבצים
פעל כזרוע ENGINEERING + SECURITY + RECOVERY תחת המאסטר היחיד HILA × DANI-DIN V101. **אל תפתח מאסטר חדש, אל תיצור גיליון מתחרה, אל תבנה מנוע מאפס.** מקור אמת: SHMIDT V101 LIVE ID 1QbptN7Y63Fr5CM8DhBu43-o93KZ_SQF5oEpKEQSwWLI; OPEN QUEUE task ENGINE-101; Receipts; Project Vision Docs. GitHub private repo michaels7482-commits/11, Issue #37 (https://github.com/michaels7482-commits/11/issues/37).
ענפי בסיס קיימים: delivery/dani-din-101-0-7-20261007, fix/v101-windows-autostart-cutover-20261008. עבודתך רק בענף audit/v101-preflight-hardening-20261008 או בענף מבודד חדש המסתעף ממנו. אל תבצע merge ל-main או release ללא שער.
קרא תחילה: DANI_DIN_DELIVERY/dani-din/SETUP_WINDOWS.ps1, connection/INSTALL_AND_CONNECT.ps1, scripts/WindowsTaskCutover.ps1, scripts/WindowsReadOnlyAudit.ps1, scripts/desktop_launcher.py, קובצי policy/AGENTS, config, storage ומסמכי Issue #37. השתמש במקור האמיתי; אל תנחש API או נתיב.

## שני המכשירים
- לפטופ = ASUS TUF Gaming A16 FA608WV, RDC ID 16198b2c-5e90-450e-9355-380f6f21ee42. להשתמש בכינוי "לפטופ" בכל לוג/מפה; לא לשנות hostname של Windows בשלב האבטחה.
- נייח = מיכאל-חיים, RDC ID 6aff93e2-4252-4848-a06e-03e2713e620f.
- בשני המחשבים בוצעו פקודות PowerShell חיות דרך Desktop Commander אחרי חידוש מכסת הכלים. אמת מחדש מצב והרשאה לפני עבודה.
- אין לפגוע בתמונות, קוד, תיקים רפואיים/משפטיים, כרטיסי זיכרון, משתמשים, ספריות, ארכיונים, סנכרון Git/Drive, זיכרון המנוע, כרום האישי או טאבים מוצמדים.
- ZERO-SPEND: אישור הבעלים לתשלום קיים עבור Remote Desktop Commander אינו אישור להוצאות נוספות, מפתחות API או חידושי מנויים.

## ראיות ידועות — לא למחוק, לא להפריז
1. Defender Antivirus, RealTimeProtection ו-TamperProtection נראו פעילים בשני המחשבים. יש היסטוריית ClickFix בלפטופ וזיהויי Wacatac/Kepavll/PUA שונים בנייח, שדווחו לא פעילים בעת הבדיקה. **זה לא מוכיח שהמחשבים נקיים.** בדוק חשד כראיה/השערה, לא כהכרעת Malware.
2. אירועי Defender 5007 רבים. בדגימה שינויי Features/Controls, EcsConfigs, CoreService/WdConfigHash ללא הוכחה להחרגת כונן/כיבוי. נדרש correlation מלא עם processes, actions, user/time, detection.
3. Tampermonkey Edge גרסה 5.5.0 ID iikmkjmpaadaobahmlepeloendndfphd נמצא בפרופיל Default בשני המחשבים; ה-update URL הרשמי של Edge. דומיין tampermonkey.net רשמי, אבל Userscripts, הרשאות, updateURL, require, match ונתונים לא נבדקו — סווג בנפרד; לא להסיר או להריץ בלי שימור ראיות.
4. 8 Scheduled Tasks הושבתו באופן הפיך לאחר Export XML+SHA-256 ואומת Disabled:
לפטופ — SHMIDT_AI_BRIDGE_CAPTURE; SHMIDT_Quiet_Backup_2h; SHMIDT_Quiet_Guardian_15min; SHMIDT_Quiet_Night_0230.
נייח — DANI_DIN_Supreme_Doctor_15min; SHMIDT_Quiet_Backup_2h; SHMIDT_Quiet_Guardian_15min; SHMIDT_STUDIO_S22_REHEARSAL_20261002.
יש גיבויי XML/manifest תחת %LOCALAPPDATA%\SHMIDT_V101_SECURITY_REVIEW\<UUID>. אל תפעיל מחדש משימות ישנות בלי QA ו-gate. המשימה HILA_DANIDIN_Daily_Backup נותרה פעילה בנייח.
5. גיבוי נייח 07.10.2026 23:20 ב-D:\מיכאל חדש\מערכת וכלי עבודה\גיבויים\HILA_DANIDIN_DAILY\2026-10-07_232002 — manifest של 87 קבצים, אפס חסרים, שלושה hashes תואמים. **שחזור לא הורץ; שלושה מדגמים אינם הוכחת שלמות 87.**
6. בפורטים 7475/7476 לא היו listeners בעת הבדיקה; זה לא מוכיח שאין סוכן באפיק אחר. בתיקיית %LOCALAPPDATA%\DaniDinV101 בלפטופ לא נמצאה התקנה כמצופה; ייתכנו runtimes אחרים.
7. מתקין ראשוני משאיר Scheduled Task ישנה במצבים מסוימים, אינו מאמת את גרסת ההפעלה העתידית, עלול לדווח setup success למרות כשל autostart, ואינו מבדיל כראוי בין staging, start, persistent start, recovery, security. תיקוני מקור בודדים כבר נכתבו בענף מבודד — לא נבדקו על Windows מלא.

## איסורים ותנאי עצירה
אל תריץ format/reset, git clean -fdx, git reset --hard, הסרת תיקיות, מחיקת משימות Windows, הסרת User profile, שינוי Defender exclusions, הורדת AV, שינוי browser policy, winget/install לא מאומת, ניקוי TEMP/לוגים, שליחת חומר פרטי לענן או צילומי מסך מכילים מידע רגיש. לא לשנות שם מחשב או לבצע reboot ללא Gate ברור ואישור.
אסור לסגור Chrome האישי או להשתמש בו כחלון עבודה; אוטומציות UI רק בחלון Edge/Chromium נפרד ומבודד שהמערכת יצרה ואפשר לסגור אותו בלבד.
כתיבת קוד על branch מבודד וקריאות read-only במכשירים מותרות; שינוי שירות פעיל, reboot, restore על נתוני מקור או התקנה חדשה במחשב אמיתי מצריכים אישור לאחר QC.

## G0: Inventory ואבטחת ראיות — read-only
לכל מכשיר: Device ID, machine SID, user SID, OS/build, Python/PowerShell, clock, backup location, disk health, Windows Scheduled Tasks (XML/trigger/action/SID/state/last result), Service/Startup, processes, Authenticode signatures, SHA-256, ports and bind addresses, browser extensions and Userscripts metadata, Defender status/threat history/exclusions/event 5007/Operational, ACL/junction/reparse, gateway source, last install receipts. שום סיסמה/token/cookie בדוח. כל תצפית מקבלת זמן/מכשיר/פקודה/Hash/Scope.

## G1: Consistent backup + restore rehearsal
Inventory של DBs, SQLite WAL/SHM, application memory/ledger, audit chain, photos/project refs, local Git working trees including uncommitted/untracked files, configs/venvs, tasks XML, backup manifests. **ל-SQLite פעיל השתמש ב-Online Backup API ולא ב-copy של db לבדו**. צור עותק נוסף חדש ללא overwrite במיקום מבודד; manifest עם relative path, size, SHA-256, UTC, device ID, owner SID, source path, provenance. בדוק *כל* hashes. שחזר לסביבת sandbox בלבד, PRAGMA integrity_check והשוואת records/log chain. לא להריץ EXE/APK מתוך גיבוי חשוד. Restore gate פתוח עד מבחן אמיתי.

## G2: Malware/intrusion triage
ניתוח ראיות Defender ותצורתו, Sysmon אם קיים, process ancestry, Task Scheduler events, Autoruns-equivalent inventory, drivers/signatures, Defender scan freshness, firewall, downloads provenance, URL/domain reputation. Tampermonkey: permissions, @match, @require, @updateURL, @connect, user script list וביקורת קוד בלי להריץ אותם. אם נמצא איום פעיל — תעד ופתח INCIDENT gate לבידוד/סריקה; Defender Offline מחייב אתחול ולכן Human Gate. אין להסיק "נקי" מ-IsActive=false, ולא להסיק rootkit מצילום או מאירוע יחיד.

## G3: תיקון קוד המתקין בענף בלבד
יישם TDD — failing tests קודם, תיקון אחר כך, regression, QA:
1. Bind ו-PIN לקוד source/hash/signature, target Device ID, SID, expected path/version; reject different hardware.
2. stage versioned install ללא דריסה, reparse/junction escape, untrusted download או הרצת כלי שלישי ללא consent.
3. Fail-closed כאשר task קיימת מצביעה לגרסה/נתיב/args/hash/SID אחרים. export XML עם hash קודם; transactional cutover, אימות target process PID+exe path+SHA+port+auth, post-relogon start, rollback XML+enabled state במקרה כשל.
4. נעילת התקנה עם try/finally גם ב-Start-Transcript failures, JSON תקין UTF-8 ללא BOM כשנדרש, כתיבה אטומית, manifest readback, hash chain audit, idempotent merge.
5. ללא webbrowser.open ברירת מחדל או מגע בכרום אישי; no-browser ברירת מחדל.
6. הפרד receipts: INVENTORY_PASS, BACKUP_PASS, RESTORE_PASS, STAGE_PASS, RUNTIME_PASS, AUTOSTART_PASS, SECURITY_ASSESSED. שום "SUCCESS" כוללני ללא כל השערים.
7. gateway loopback-only, verified origin/auth, no open relay, no accidental public listener, no secret in logs, no unsigned launcher.
8. לכל שגיאה return code לא־אפס ותיעוד האבחנה; rollback אמיתי, לא רק הודעת "שחזרתי".

## G4: מבחני כשל ועצמאות
לפחות 20 תרחישים מדידים במכונת Windows VM עם data fixtures בלבד: stale task, wrong SID, wrong device, XML broken, active WAL, SQLite corruption, disk-full, partial backup, invalid hash, crashed transcript/mutex, interrupted install, duplicated run, lost network, suspicious port owner, unauthorized browser open, malicious junction, JSON BOM on PowerShell 5.1, missing privileges, root folder read-only, Defender anomaly, offline restore. לכל תרחיש F001..F020+ expected/actual, evidence, PASS/FAIL, rollback. Linux CI אינו Windows physical proof.

## G5: הפעלה הדרגתית בלבד
בחירת מכשיר אחד אחרי G0-G4+owner gate. אפשר לשקול **לפטופ תחילה** רק אם גיבוי שלו שוחזר ואומת; אם לא, העדף VM/מכשיר שהסיכון בו נמוך יותר. שמור את המכשיר השני כנקודת ייחוס. אין התקנה בשניהם במקביל, אין reboot אוטומטי. בדוק surviving engine identity, memory/ledger continuity, autostart enabled only if approved, heartbeat vs real file/hash, rollback under load, no changes to Chrome. רק לאחר stable observation מציעים התקנה במכשיר השני. S22/Android הוא Gate נפרד.

## G6: שכבות קבועות במנוע — אבטחה, למידה ושחזור
מנוע local-first עם daily read-only posture checks, weekly deep diff ו-monthly isolated restore drill. בקרת Defender signatures/history/tamper, Scheduled Tasks, services/startup, drivers, Git integrity, hashes, Userscripts permissions/remote update, firewall/listening ports, OAuth/app connectors, backup completeness, restoreability, owner memories/project vision and central task ledger. התרעות רק על שינוי משמעותי. כל תזמון יחויב להיות מאומת כ-installed; אל תבטיח ניהול 24/7 על סמך מסמך קוד בלבד.

## תוצרים שהגדרת לסיום
A. PR פרטי אחד מ-branch מבודד, ללא merge, קישור Issue #37; diff+threat model.
B. docs/SECURITY_EVENT_20261008_EVIDENCE_HE.md — מטריצת ראיות מקור/מכשיר/זמן/hash/severity.
C. docs/RECOVERY_MATRIX_HE.md — לפחות ארבעה מסלולי התאוששות: קוד/תצורה, DB+ledger, Windows scheduled tasks, גיבויים מקומיים+Drive/Git לא תלויי אתר, וחמישי לאירוע malware.
D. docs/INSTALL_RESTORE_QC_HE.md — תוצאות אמיתיות של Windows runner/VM, 20+ fault tests, hash, rollback proof, ומה עדיין לא מאומת במחשב הבעלים.
E. scripts בטוחים: backup consistent, SHA manifests, restore sandbox, task XML export, installer transactional cutover, Defender/userscripts audit read-only.
F. עדכון Issue #37 ו-ENGINE-101 במקור האמת עם Receipt. לא לפתוח workbook/master חדש; לא להכריז RECOVERED בלי E2E.

## שימוש חסכוני במודל ובכלים
ב-Codex בחר GPT-6.1 Sol Medium אם זמין; לחלופין GPT-5.6 Sol Medium. למטלות מכניות Luna Low/Medium אם זמין. סבב Astra/High אחד בלבד לביקורת אבטחה מסכמת לאחר שבוצעו בדיקות; לא להשאיר על High כברירת מחדל. ללא רכישת קרדיטים.
מקסימום שתי חזרות זהות על פקודה נכשלת; במקום retry עיוור לבצע root-cause analysis. חובה לעבוד בכמה זרועות בלתי תלויות (source hardening, tests, recovery) ללא שינוי אותו קובץ בו זמנית, ולדווח תוצאות מוכחות.

## הצעד שאתה מתחיל מיד
Read Issue #37 and actual branch HEAD → code audit + F001..F020 test plan → implement G1 safe backup & VM restore tests → fix G3 installer → run Windows VM QC and negative tests → file receipts with hashes. **המשך עד להשלמת פעולות בטוחות; אל תחזיר לבעלים כשל כלים טכני שניתן לעקוף במסלול מאושר.**
הכלל העליון: אין אובדן חומר, אין הצלחה מדומה, אין התקנה עיוורת ואין תלות בענן יחיד.