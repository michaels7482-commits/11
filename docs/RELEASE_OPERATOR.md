# לא מחכים לקצה — מסלול Release מבוקר

המסמך מיועד לבעלי תפקיד מקצועיים ומנהלי המוצר שקיבלו הרשאת כתיבה למאגר. הוא אינו מיועד למשתמשי הקצה.

## מקורות האמת

- תוכן ומספרי תמיכה: `org-config/content-he.json`
- Theme/מראה ונגישות: `org-config/theme-he.json`
- Google Play Store Listing: `org-config/store-listing-he.json`
- מצב שחרור פעיל: `docs/SOS_RELEASE_TRUTH_HE.md`

אין להכניס אנשי קשר פרטיים לאף אחד מקבצי הארגון. אנשי הקשר של כל משתמש נשמרים רק במכשיר שלו.

## שערים סטטיים לפני Build

יש להריץ ולדרוש PASS מכל השערים הרלוונטיים:
- `python3 tools/apply_org_config.py`
- `python3 tools/check_org_sync.py`
- `python3 tools/check_theme_config.py`
- `python3 tools/check_store_listing.py`
- `python3 tools/check_policy_consistency.py`
- `python3 tools/release_gate_77.py`

אסור לעקוף שגיאה באמצעות Lint baseline, השבתת Gate או שינוי `minSdk` רק כדי להסתיר אי־תאימות.

## לפני Release

1. לאמת מחדש את כל מספרי התמיכה מול המקורות הרשמיים ובמקרה של הלומבולנס גם מול הארגון עצמו.
2. לקבל אישור מקצועי לניסוחי המצוקה וההודעות.
3. לוודא ש־Privacy Policy, Data Safety, Store Listing והרשאות ה־Manifest מתארים את אותה התנהגות בפועל.
4. להריץ את שלושת מסלולי ה־CI על ה־commit המדויק: `Build Android APK`, `Product Release QA Gates`, `Android Emulator Smoke`.
5. אין להמשיך אם אחד מהם אדום או אם ה־job נכשל לפני הקצאת runner ואין ראיית Build אמיתית.
6. לבצע QA על מכשירי Android אמיתיים, כולל Samsung ו־Pixel/Android נקי, עם SIM פעיל. לבדוק גם מכשיר dual-SIM.
7. לבדוק ידנית: הוספת אדם, כמה אנשים באותה רמה, בחירת יעד SOS מדויק, הרשאת SMS, לחיצה אחת על הווידג׳ט, כשל שליחה, ביטול הרשאה, שינוי יעד, מחיקת יעד, אתחול המכשיר ועדכון גרסה.
8. לבדוק TalkBack, RTL, טקסט גדול, מצב כהה, Reduced Motion וסיבוב מסך.
9. לוודא שהרמזור אינו נשען על צבע בלבד ושינוי Theme לא שינה שום יעד או ניתוב.

## חתימת Release

מפתח החתימה אינו נשמר במאגר. בעל המוצר מגדיר ב־GitHub Secrets או ב־Environment `production-release` את:

- `ANDROID_KEYSTORE_BASE64`
- `ANDROID_STORE_PASSWORD`
- `ANDROID_KEY_ALIAS`
- `ANDROID_KEY_PASSWORD`

לאחר מכן מפעילים ידנית את workflow:

`Build Signed Product Release`

ה־workflow צריך:
- להחיל את תוכן הארגון וה־Theme המאושרים.
- להריץ את שערי הבטיחות, המדיניות וה־Lint.
- לבנות APK ו־AAB חתומים.
- לאמת את חתימת ה־APK.
- ליצור SHA-256 לשני הקבצים.
- לשמור את commit המקור ואת קבצי ה־config ששימשו לבנייה.

## הרשאת SEND_SMS ב־Google Play

ה־SOS הישיר משתמש ב־`SEND_SMS` רק לאחר הגדרה מפורשת בזמן רגוע ורק לאדם פרטי מדויק שהמשתמש בחר מראש ל־SOS. אין קריאת SMS ואין שליחה אוטומטית לגוף רשמי. לפני פרסום ב־Google Play יש להשלים את Permissions Declaration ולפעול לפי החלטת הבדיקה של Google Play.

## כלל עצירה

APK שנבנה בהצלחה עדיין אינו מוצר חירום מוכן להפצה. Release להפצה רחבה מותר רק לאחר שכל השערים הירוקים מתייחסים לאותו commit, חתימה יציבה, QA על מכשירים אמיתיים, אימות מספרים, אישור הניסוחים, התאמת מסמכי הפרטיות והחנות והשלמת מסלול ההרשאה הרלוונטי להפצה.
