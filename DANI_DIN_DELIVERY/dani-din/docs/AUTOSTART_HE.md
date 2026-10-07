# הפעלה אוטומטית אופציונלית

דני־דין יכול לרוץ בתהליך מקומי המנוהל על ידי מערכת ההפעלה. `scripts/generate_service.py` מייצר קובץ הגדרה בלבד בתוך תיקיית הפרויקט: הוא אינו מתקין שירות, אינו מפעיל אותו ואינו כותב לתיקיות מערכת. ההתקנה וההפעלה בהמשך נעשות בפקודות שתבחר להריץ בעצמך. אין צורך בתשלום או בשרת ענן.

התקן תחילה את הפרויקט באמצעות `install.cmd`/`install.sh`, ובדוק שההפעלה הידנית עובדת. עצור את המופע הידני לפני הפעלת השירות; רק מופע worker אחד יכול להיות פעיל על אותה תיקיית נתונים. ההגדרות נוצרות עם נתיבים מוחלטים למיקום הנוכחי של הפרויקט ול־`.venv`. אם מזיזים את הפרויקט, צריך ליצור הגדרה חדשה ולעדכן את השירות.

הגנרטור משתמש ב־`DANI_DATA_DIR`, ב־`DANI_WORKSPACE_DIR`, בפורט ובבחירות המודלים מהמסוף שמריץ אותו, או בברירות המחדל. אפשר לתת במפורש `--data-dir`, `--workspace-dir` ו־`--port`. קובץ `.env` אינו נקרא אוטומטית. הוא מסרב לדרוס קובץ קיים; כדי להפיק הגדרה מתוקנת בחר שם output חדש. הוא אינו שומר את token הכניסה או את מפתח חתימת ההרשאות בקובץ השירות.

## Linux עם systemd למשתמש

מתוך תיקיית הפרויקט:

```sh
.venv/bin/python scripts/generate_service.py --format systemd --output config/services/danidin.service
```

פתח וקרא את `config/services/danidin.service`. לאחר שבחרת להתקין אותו למשתמש הנוכחי:

```sh
mkdir -p "$HOME/.config/systemd/user"
cp config/services/danidin.service "$HOME/.config/systemd/user/danidin.service"
systemctl --user daemon-reload
systemctl --user enable --now danidin.service
systemctl --user status danidin.service
```

הגדרה זו מנסה להפעיל מחדש תהליך שנכשל, עם השהיה של חמש שניות. לצפייה בפלט:

```sh
journalctl --user -u danidin.service -n 50
```

לעצירה וביטול ההפעלה האוטומטית:

```sh
systemctl --user disable --now danidin.service
```

זהו שירות משתמש; המשך ריצה לאחר logout תלוי בהגדרת session/lingering במחשב. הגנרטור אינו משנה אותה ואינו דורש הרשאות מנהל. במערכת ללא systemd השתמש בהפעלה הידנית או במנהל התהליכים שבחרת.

## macOS עם LaunchAgent

מתוך תיקיית הפרויקט:

```sh
.venv/bin/python scripts/generate_service.py --format launchagent --output config/services/local.danidin.plist
plutil -lint config/services/local.danidin.plist
```

אחרי בדיקת הנתיבים ובחירתך להתקין:

```sh
mkdir -p "$HOME/Library/LaunchAgents"
cp config/services/local.danidin.plist "$HOME/Library/LaunchAgents/local.danidin.plist"
launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/local.danidin.plist"
launchctl print "gui/$(id -u)/local.danidin"
```

ה־LaunchAgent מתחיל עם session המשתמש ומנסה להפעיל מחדש תהליך שנכשל. פלט נכתב בקובצי `danidin.stdout.log` ו־`danidin.stderr.log` לצד ההגדרה המקורית בתוך `config/services`. לעצירה:

```sh
launchctl bootout "gui/$(id -u)/local.danidin"
```

כדי למנוע הפעלה בכניסה הבאה, לאחר העצירה העבר את `local.danidin.plist` מ־`~/Library/LaunchAgents` לתיקייה שאינה נטענת אוטומטית. ה־LaunchAgent אינו daemon של המערכת ואינו פועל כשהמחשב כבוי. Chromium בחלון גלוי דורש session גרפי מתאים.

## Windows עם Task Scheduler

ב־Command Prompt מתוך תיקיית הפרויקט:

```bat
.venv\Scripts\python.exe scripts\generate_service.py --format windows-task --output config\services\danidin-task.xml
```

נוצרים שני קבצים: XML של המשימה וקובץ `danidin-task.xml.env.json` עם משתני הסביבה המקומיים. ה־XML מפעיל את מפרש ה־venv ואת `scripts/service_runner.py`, שטוען את ההגדרות ומפעיל את השרת. אין command shell שמרכיב פקודה ממחרוזת. שמור את קובץ ה־JSON במיקום המקורי שאליו מצביע ה־XML.

פתח ובדוק את הקבצים. לאחר שבחרת להתקין משימה למשתמש הנוכחי:

```bat
schtasks /Create /TN DaniDinLocal /XML config\services\danidin-task.xml
schtasks /Run /TN DaniDinLocal
schtasks /Query /TN DaniDinLocal /V /FO LIST
```

המשימה מוגדרת לכניסת המשתמש, עם הרשאות המשתמש הרגילות, ללא שמירת סיסמה וללא בקשת הרשאות גבוהות. Task Scheduler מנסה עד שלוש הפעלות חוזרות לאחר כשל, בהפרש דקה. אם מדיניות המחשב חוסמת יצירת task, אפשר להמשיך להשתמש בהפעלה הידנית.

לעצירת המשימה ולביטול הפעלה אוטומטית:

```bat
schtasks /Change /TN DaniDinLocal /Disable
schtasks /End /TN DaniDinLocal
```

`/End` עוצר את התהליך דרך Task Scheduler; זו אינה הבטחה לעצירה נקייה כמו Ctrl+C בהפעלה ידנית. התור העמיד ויומן השחזור נועדו להתאוששות בהפעלה הבאה. לפני שחזור מהמסוף ודא שהמשימה אינה רצה ושלא תופעל מחדש באמצע התחזוקה. להחזרת ההפעלה האוטומטית השתמש ב־`schtasks /Change /TN DaniDinLocal /Enable`; להחלפת הגדרה קיימת עדכן אותה ב־Task Scheduler לאחר בדיקה.

## מגבלות ואימות

ניהול תהליך אינו ״תמיד פעיל״: כיבוי, שינה, logout, דיסק מלא או תקלה במערכת יכולים לעצור עבודה. ההגדרות שומרות על השרת המקומי ב־`127.0.0.1`; הן אינן פותחות פורט ציבורי. גישה למודלים ולדפדפן דורשת שהם יותקנו בנפרד ויהיו זמינים לחשבון שמריץ את התהליך.

בדיקת serialization של קובץ systemd/plist/XML אינה בדיקה שהשירות הותקן ופעל במערכת שלך. בדוק status ופלט אחרי ההתקנה; לוח השליטה זמין באותה כתובת והכניסה משתמשת באותו token מקומי. הגדרת CI ב־[tests.yml](../.github/workflows/tests.yml) מריצה בדיקות runtime ב־Windows/macOS/Linux כאשר היא מופעלת ב־GitHub, ושומרת דוחות עם failures ו־skips. עצם קיום ה־workflow אינו טענה שכל המערכות כבר נבדקו.
