# הפעלה עצמאית וגשר אופציונלי ל־Desktop Commander

V101 פועל בעצמו: לוח שליטה דני־דין × הילה, כלי workspace, תזמון, קבלות וצ׳אט מקומי אופציונלי. אין צורך להתקין Desktop Commander, לקנות קרדיטים או לפתוח חשבון ענן. אחרי ההתקנה, `start.cmd`/`start.sh` פותחים את הממשק עם handoff קצר בלי להעתיק מפתח. הפקודות בהמשך מיועדות למנהל ההתקנה; Desktop Commander יכול לשמש גשר אופציונלי בלבד.

## Windows

חלץ את הארכיון, לדוגמה אל `C:\DaniDin\dani-din`, וודא שהקובץ `requirements.lock` נמצא שם. השתמש במסוף Command Prompt או בקש מ־Desktop Commander לפתוח `cmd.exe`. שנה את הנתיב אם בחרת תיקייה אחרת. הרץ כל שלב והסתכל על קוד החזרה לפני המעבר לבא:

```bat
cd /d C:\DaniDin\dani-din
py -3 --version
install.cmd --allow-network
.venv\Scripts\python.exe -m danidin demo
.venv\Scripts\python.exe -m danidin doctor
start.cmd
```

גרסת Python חייבת להיות 3.12 ומעלה. אם `py` אינו מותקן אבל `python` כן, אפשר לבדוק באמצעות `python --version`; סקריפט ההתקנה יודע להשתמש בו. ב־PowerShell השתמש ב־`Set-Location -LiteralPath "C:\DaniDin\dani-din"`, `Get-Command python`, `python --version`, `./install.cmd --allow-network`, `./start.cmd`; פקודות Python עצמן זהות.

`start.cmd` הוא תהליך שרת ממושך כשאין מופע קיים; אם המנוע כבר פעיל, הוא פותח שוב את הממשק. בכלי הפעלת התהליך של Desktop Commander בחר timeout קצר כדי לקבל מזהה תהליך, והשתמש בכלי קריאת פלט לעקוב אחריו. אין צורך להפעיל כמנהל. היישום פותח את דפדפן המערכת ונכנס דרך nonce חד־פעמי של 60 שניות; מפתח הבעלים אינו מודפס. Chromium של נץ נשאר אופציונלי.

## Linux/macOS

```sh
cd /path/to/dani-din
python3 --version
sh install.sh --allow-network
.venv/bin/python -m danidin demo
.venv/bin/python -m danidin doctor
sh start.sh
```

התקנה משתמשת ב־Python הראשי שב־PATH. אם מותקנת אצלך גם גרסה ישנה, אפשר להפעיל במפורש `python3.12 scripts/bootstrap.py --allow-network`. המערכת אינה משנה PATH או מתקינה Python בשבילך.

## תיקיית נתונים פרטית

ברירת המחדל היא `data` בתוך תיקיית הפרויקט. כדי לשמור בנפרד, הגדר את המשתנה לפני init, demo, serve ושאר פקודות התחזוקה, באותו מסוף:

Command Prompt:

```bat
set DANI_DATA_DIR=C:\Users\YourUser\DaniDinData
```

PowerShell:

```powershell
$env:DANI_DATA_DIR = "C:\Users\YourUser\DaniDinData"
```

bash:

```sh
export DANI_DATA_DIR="/path/to/private/DaniDinData"
```

`YourUser` והנתיב הם ערכים לדוגמה, ויש להחליף אותם למיקום שלך. ב־Windows הגבלת גישה לקבצים מסתמכת על הרשאות המשתמש והתיקייה; הגיבויים אינם מוצפנים. קובצי `access.token` ו־`lease.key` נשארים מקומיים. אל תשתמש בתיקייה משותפת לכל משתמשי המחשב.

## התקנה ללא אינטרנט

ליבת המנוע אינה צריכה אינטרנט כדי להריץ demo ולנהל נתונים, אך חבילות Python חייבות להיות מותקנות. אפשר להכין wheelhouse במחשב עם אינטרנט ובעל אותה מערכת הפעלה, ארכיטקטורה וגרסת Python כמו מחשב היעד. Windows:

```bat
install.cmd --allow-network --download-wheelhouse C:\DaniDinWheels
```

Linux/macOS:

```sh
sh install.sh --allow-network --download-wheelhouse /path/to/DaniDinWheels
```

העתק את הפרויקט ואת תיקיית ה־wheels למחשב היעד. במחשב היעד:

```bat
install.cmd --wheelhouse C:\DaniDinWheels
```

או:

```sh
sh install.sh --wheelhouse /path/to/DaniDinWheels
```

אפשרות זו משתמשת ב־`--no-index` ובחבילות מקומיות בלבד. אם wheel חסר או לא מתאים למערכת, ההתקנה נעצרת; היא אינה עוברת מעצמה לרשת. Python עצמו צריך להיות מותקן מראש. Ollama, משקלי מודלים ו־Chromium אינם כלולים ב־wheelhouse; העבר אותם בנפרד לפי הוראות הספק אם בחרת להשתמש בהם. בלי שלוש היכולות האלה אפשר עדיין להריץ את מסלול המחקר המקומי.

## הפעלה ובדיקה

לוח השליטה הוא הממשק הראשי. כלי workspace מאפשרים קריאה, רשימה וחיפוש, ובקשות כתיבה או argv באישור. כדי לבחור תיקייה אחרת הגדר `DANI_WORKSPACE_DIR` באותו אופן כמו `DANI_DATA_DIR`. ברירת המחדל היא `workspace` תחת תיקיית הנתונים. פקודה שאישרת רצה עם הרשאות המשתמש שלך ואינה sandbox ברמת מערכת ההפעלה; בדוק אותה לפני אישור.

אפשר להתחיל צ׳אט מקומי דרך `.venv\Scripts\python.exe -m danidin chat` ב־Windows, או `.venv/bin/python -m danidin chat` ב־Linux/macOS, לאחר התקנה עצמאית של Ollama ומודל זמין. אין ניהול קרדיטים ואין מפתח ענן. בלי מודל כלי הקבצים והמחקר עדיין זמינים.

לאחר הכניסה לממשק, פתח את המקורות והממצאים שה־demo יצר. ליצירת משימת רשת, רשום קודם מקור HTTPS ציבורי, בדוק שאתה מורשה לקרוא אותו ואשר את המקור בממשק. המערכת אינה מתעלמת מ־robots, אינה מתחברת לחשבון ואינה ניגשת ל־localhost/private IP דרך מקור מחקר. יש לתהליך גישה לרשת רק כאשר אתה בוחר מקור רשת או משתמש ב־Ollama מקומי; demo משתמש בקבצים בלבד.

לפני שימוש אישי משמעותי, אפשר להריץ:

```bat
.venv\Scripts\python.exe scripts\verify_release.py
```

או:

```sh
.venv/bin/python scripts/verify_release.py
```

הבדיקות משתמשות בתיקיות זמניות, ויוצרות דוחות אמיתיים ב־`artifacts`. יש לקרוא failures ו־skips; אי־זמינות של מודל/דפדפן אופציונלי אינה הצלחה של אותו רכיב. בדיקות inference אמיתי דורשות התקנת מודל ובדיקה שלו אצלך.

## עצירה ושחזור

לסגירה נקייה לחץ Ctrl+C במסוף של השרת. ב־Desktop Commander אפשר לשלוח SIGINT/interrupt לתהליך שנשמר, לפי הכלים והמערכת שלך; וודא בפלט שהוא נסגר לפני שחזור. `python -m danidin stop` מבקש לעצור את ה־worker דרך השרת המקומי; הוא אינו תחליף לסגירת השרת לפני תחזוקה מהמסוף.

אחרי הסגירה, הרץ `snapshot` עם מפרש ה־venv, שמור את השם שהוחזר, ובהמשך `restore NAME`. שחזור מוודא את קובצי הגיבוי ומייצר גיבוי בטיחות קודם. אם התיקייה אינה התיקייה של המשתמש הנוכחי, אל תנסה להתגבר על כך באמצעות הסלמה אוטומטית; העתק את הפרויקט והתיקייה הפרטית למקום שאתה שולט בו.

## הנחיה מוכנה למסירה לסוכן Desktop Commander

> הפעל את פרויקט Dani Din × Hila V101 בתיקייה שבחרתי. קרא README.md. בדוק Python 3.12 ומעלה. הרץ install עם --allow-network רק אם אישרתי הורדת חבילות, או עם --wheelhouse לתיקייה שנתתי. אל תוריד מודלים או Chromium ואל תגדיר שירות בתשלום. הרץ demo ו־doctor וקרא תוצאות. הפעל start לפתיחת הממשק דרך handoff, בלי לקרוא או להעביר token. שמור מזהה תהליך ועקוב אחר הפלט. אל תמחק נתונים ואל תשחזר כשהשרת פעיל. הרץ בדיקות ושמור failures/skips בלי סודות; Desktop Commander אינו דרישת runtime.

זהו מדריך הפעלה, ולא חיבור תוכנה מיוחד בין המנוע ל־Desktop Commander. המנוע אינו מעניק לכלי חיצוני הרשאות נוספות.

## שרת MCP למי שבוחר לקוח חיצוני

שרת הכלים המקומי מופעל דרך `.venv\Scripts\python.exe -m danidin mcp` או `.venv/bin/python -m danidin mcp`, מתוך תיקיית הפרויקט. הוא מדבר MCP דרך stdio; אין צורך לחשוף פורט חדש. לחיבור מלקוח גרפי התחל מ־[mcp.example.json](../config/mcp.example.json), החלף את הנתיבים למקומות שלך והוסף את ההגדרה לפי פורמט הלקוח. הדוגמה משתמשת בנתיב מוחלט אל `scripts/mcp_server.py`; ה־launcher מוצא את הפרויקט מכל תיקיית התחלה, ואין צורך בשדה `cwd`.

לכלי MCP אין סמכות לאשר פעולה; היכנס ללוח השליטה המקומי לצפייה בתצוגה המקדימה ולהחלטה. אם הלקוח משתמש במודל ענן, תוצאות שהוא קורא עלולות להגיע לספק שלו. עצמאות מלאה מחייבת שגם הלקוח שבחרת והמודל שלו יהיו מקומיים. החיבור הזה אינו נחוץ להפעלת דני־דין בממשק העצמאי.

## חבילת Python להעברה עם בדיקת hashes

אפשר להכין wheelhouse עם manifest במקום הורדה בלבד. מתוך תיקיית הפרויקט במחשב תואם המחובר לרשת:

```sh
python3 scripts/build_wheelhouse.py --allow-network --output /path/to/DaniDinWheels
```

ב־Windows השתמש ב־`py -3 scripts\build_wheelhouse.py --allow-network --output C:\DaniDinWheels`. לפני התקנה במחשב היעד, בדוק מקומית:

```sh
python3 scripts/build_wheelhouse.py --verify /path/to/DaniDinWheels
```

אחרי שהבדיקה עוברת, הרץ את סקריפט ההתקנה עם `--wheelhouse`. ה־manifest בודק SHA-256 של wheels והתאמה לקובץ הנעילה; הוא אינו חתימה של ספק ואינו הוכחת תאימות למערכת אחרת. חבילות מודלים, Ollama, Python עצמו ו־Chromium מועברים בנפרד רק אם בחרת בהם.
