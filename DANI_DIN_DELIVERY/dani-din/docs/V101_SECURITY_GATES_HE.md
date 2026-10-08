# שערי אבטחה ושחזור V101 — 2026-10-08

מסמך זה מתעד ביצוע בענף המבודד
`fix/v101-backup-restore-hardening-20261008`, שמסתעף מ־
`audit/v101-preflight-hardening-20261008`. הוא אינו אישור התקנה או שחרור.

## היקף הביקורת

נבדקו מקורית `tools/v101_snapshot.py`, מנגנון ה־snapshot החתום הקיים
ב־`danidin/snapshots.py`, חוזה ההתאוששות, סקריפטי Windows read-only/cutover,
המתקין, ה־gateway וה־desktop launcher. גבולות האמון שנבדקו: מסד חי וקובצי
WAL, תיקיית snapshot הנשלטת חיצונית, מפתח זהות השחזור, זהות מכשיר/משתמש,
מקור Git ויעד restore מבודד.

## ממצאים וטיפול

| מזהה | חומרה | ממצא | מצב |
|---|---:|---|---|
| G1-01 | גבוהה | מניפסט כלי ה־pre-install כלל hashes אך לא אימות קריפטוגרפי; תוקף בעל כתיבה יכול היה לשכתב payload, hashes וזהות יחד. | תוקן: HMAC-SHA256, key-id והשוואה בזמן קבוע; מפתח שגוי או שינוי מניפסט נחסמים. |
| G1-02 | גבוהה | לא נרשמו device ID, owner SID ו־source Git SHA בראיית הגיבוי. | תוקן: שדות חובה עם אימות תחביר וחתימה כחלק מהמניפסט. |
| G1-03 | בינונית | לא היו מבחני רגרסיה לכלי snapshot/restore החדש. | תוקן: WAL פעיל, שחזור מבודד, שחיתות, חוסר DB, שינוי payload/manifest, זהות שגויה, traversal וקטיעה. |
| G1-04 | גבוהה | אין עדיין עותק מוצפן ובלתי תלוי במדיה אחרת. | פתוח; `independent_media_proven=false` נשמר במפורש. |
| G1-05 | גבוהה | כלי זה מגבה DB והוראות בלבד, לא Task XML, config, logs ומפת משימות. | פתוח; אין BACKUP PASS כולל. |
| G2-01 | לא נקבע | קיימות ראיות Defender היסטוריות, אך לא בוצעה בסבב זה בדיקת endpoint חיה. | פתוח; אין קביעה שהמכשירים נקיים או נגועים. |

## בדיקות שבוצעו בפועל

| פקודה | תוצאה | סביבה |
|---|---|---|
| `python -m unittest -v tests.test_v101_snapshot_tool` | 5/5 PASS | Linux מבודד, fixtures זמניים בלבד |
| `python -m unittest discover -s tests -v` | 431 PASS, 3 SKIP, 0 FAIL | Linux מבודד; rerun סופי אחרי הוספת HMAC |
| `python -m py_compile tools/v101_snapshot.py tests/test_v101_snapshot_tool.py` | PASS | Linux מבודד |
| `ruff check` ו־`pyflakes` על קובצי השינוי | PASS | Linux מבודד |
| `bandit -q -r` על קובצי השינוי | PASS, 0 findings | Linux מבודד |
| `git diff --check` | PASS | worktree מבודד |

## סטטוס חמשת השערים

| שער | סטטוס | ראיה חסרה |
|---|---|---|
| קוד | SOURCE_PASS | commit ו־CI מרוחק עדיין נדרשים, אך כל בדיקות המקור המקומיות עברו |
| אבטחה | PARTIAL_PASS | SAST זמין + endpoint audit חי |
| גיבוי ושחזור | PARTIAL_PASS | config/tasks/logs, מדיה עצמאית מוצפנת ושחזור מלא |
| סביבת בדיקה | PARTIAL_PASS | Windows PowerShell 5.1/VM ותרחישי F001–F020 |
| מחשב פיזי | NOT_RUN | לפטופ ASUS לאחר כל השערים והאישור המתאים |

אין לסמן `BACKUP_PASS`, `V101 OPERATIONAL` או 100% על בסיס התוצאות במסמך זה.
