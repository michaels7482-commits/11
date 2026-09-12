# Google Play — טיוטת Data Safety שמרנית

עודכן: 12.09.2026

מטרת המסמך: למנוע הצהרה מקלה או מטעה ב־Play Console. יש להצליב את הטופס בפועל מול הגרסה שנשלחת, משום ש־Google עשויה לשנות ניסוחים ושדות.

## עובדות טכניות של גרסת Android

- אין חשבון משתמש.
- אין Android `INTERNET` permission.
- אין analytics, ads או SDK מעקב.
- אין `READ_CONTACTS`; איש קשר נבחר ב־system picker נקודתי או מוזן ידנית.
- אין `READ_SMS` / `RECEIVE_SMS`.
- אין מיקום או מיקרופון.
- אנשי המעגל, שיוכי 🟢🟡🔴, היעד האדום והעדפות נשמרים מקומית ומוצפנים ב־Android Keystore/AES-GCM.
- גיבוי אפליקטיבי חסום.
- `SEND_SMS` משמש רק ל־SOS בלחיצה אחת לאדם פרטי מדויק שהמשתמש בחר מראש.
- אם direct SMS אינו אפשרי, האפליקציה עוברת ל־SMS composer/חלופה בטוחה ואינה בוחרת יעד אחר.

## Backup / device-transfer boundary

הנחיות האבטחה הרשמיות של Android ממליצות להחריג מידע רגיש במיוחד מגיבוי כאשר אין צורך מובהק להעבירו. עבור רמזור SOS, המעגל הפרטי, מספרי הטלפון, שיוכי הצבעים והיעד האדום הם מידע רגיש ולכן ברירת המחדל היא **לא לגבות ולא להעביר אוטומטית**.

Release gate קבוע:
- `android:allowBackup="false"` חייב להישאר פעיל.
- `android:dataExtractionRules` ו־`android:fullBackupContent` חייבים להמשיך לחסום cloud backup ו־device-to-device transfer של נתוני האפליקציה.
- אין להוסיף בעתיד cloud restore, D2D restore או sync של המעגל הפרטי בלי החלטת מוצר מפורשת, threat model, מסלול opt-in ברור ובדיקת מכשיר אמיתי.
- נתון מוצפן שאינו ניתן לפענוח **אינו שקול לנתון ריק**: כשל פענוח של המאגר המאובטח חייב להיכשל סגור ולא לגרום לדריסה אוטומטית של payload קיים. מחיקה בלתי הפיכה מותרת רק בעקבות פעולת מחיקה מפורשת של המשתמש.

הגבול הזה נועד למנוע מצב שבו שחזור חלקי, מפתח Keystore שאינו זמין או כשל אחסון זמני הופכים בטעות לאיפוס שקט של המעגל הפרטי.

## למה לא להצהיר אוטומטית “No data collected”

Google מגדיר Collection כמצב שבו נתוני משתמש מועברים מהאפליקציה מחוץ למכשיר. שליחת SMS ישירה באמצעות `SEND_SMS` מעבירה את תוכן ההודעה מחוץ למכשיר אל רשת הסלולר והנמען, אף שאין שרת של המוצר.

לכן ברירת המחדל השמרנית להגשה היא לבדוק בטופס Play Console האם יש לסמן:

- Category: **Messages**
- Data type: **SMS or MMS**
- Collected: **Yes**, אם הטופס מתייחס ל־direct SEND_SMS כהעברה מחוץ למכשיר
- Required/Optional: **Optional / user-enabled**, משום שהמשתמש יכול שלא לאשר SEND_SMS ולהישאר במסלול composer
- Purpose: **App functionality**
- Sharing: **No / user-initiated transfer exclusion**, אם שדות הטופס וההנחיות העדכניות מאפשרים זאת, משום שהנמען המדויק נבחר מראש והשליחה מתרחשת בעקבות פעולת SOS מפורשת של המשתמש

אין לסמן את ההמלצה הזו באופן עיוור: יש לקרוא את נוסח השאלה המדויק ב־Play Console ביום ההגשה ולוודא שהוא תואם להגדרות העדכניות.

## Contacts

אנשי הקשר אינם מועלים לשרת ואינם נשלחים למפתח. הגישה היא דרך picker נקודתי או הזנה ידנית, והמידע נשמר on-device. לפי הנחיות Data Safety, גישה שמתבצעת רק במכשיר ואינה מועברת ממנו אינה נחשבת Collection.

לפיכך ברירת המחדל היא:
- Contacts collected: **No**, כל עוד אין רכיב עתידי שמעביר את נתוני המעגל מחוץ למכשיר.

## Personal info / account / identifiers

- Name: אין איסוף מצד המפתח.
- Email: אין.
- User IDs: אין.
- Device IDs: אין שימוש אפליקטיבי/SDK לצורכי tracking או analytics.
- Account management: לא רלוונטי — אין חשבון.

## Location / health / audio / files / photos

לא נאספים ולא נגישים בגרסת Android הנוכחית.

## Sharing

אין מכירת מידע ואין שיתוף עם מפרסמים, analytics או שרת צד שלישי. הודעת SOS נשלחת לאדם שהמשתמש עצמו בחר. יש לבדוק את חריג ה־user-initiated action בנוסח Play Console העדכני לפני סימון Sharing=No.

## Security practices

- Data encrypted on device: **Yes** — Android Keystore + AES-GCM עבור נתוני המעגל הפרטי.
- Data encrypted in transit: היישום אינו מפעיל backend/HTTPS. SMS מועבר באמצעות תשתית הסלולר של המכשיר, ולכן אין לנסח כאילו האפליקציה מספקת הצפנת end-to-end ל־SMS.
- Users can request deletion: אין שרת ואין חשבון; המשתמש יכול למחוק את המעגל מתוך האפליקציה או להסיר את האפליקציה. יש לתאר זאת במדויק ולא להציג תהליך account deletion שאינו קיים.

## מקורות רשמיים לבדיקה ביום ההגשה

- https://support.google.com/googleplay/android-developer/answer/10787469
- https://support.google.com/googleplay/android-developer/answer/10144311
- https://support.google.com/googleplay/android-developer/answer/10208820
- https://developer.android.com/privacy-and-security/risks/backup-best-practices
- https://developer.android.com/identity/data/backup

## Release gate

אין להגיש Data Safety עד ששלושת הדברים הבאים תואמים זה לזה מילה במילה ברמת המשמעות:
1. ההתנהגות בפועל של ה־APK/AAB החתום.
2. Privacy Policy הציבורית ובתוך האפליקציה.
3. Data Safety + SMS Permissions Declaration ב־Play Console.

בנוסף, אין לקדם Release אם בדיקת recovery מראה שכשל פענוח של SecureStore יכול להתפרש כמאגר ריק ולהידרס בשמירה רגילה.

כל שינוי עתידי בהרשאות, SDK, analytics, backend, crash reporting, backup/device-transfer או שיתוף מידע מחייב פתיחה מחדש של ההצהרה.