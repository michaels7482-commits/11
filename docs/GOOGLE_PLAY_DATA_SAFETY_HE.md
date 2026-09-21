# Google Play — טיוטת Data Safety שמרנית

עודכן: 21.09.2026

מטרת המסמך: למנוע הצהרה מקלה או מטעה ב־Play Console. יש להצליב את הטופס בפועל מול הגרסה שנשלחת, משום ש־Google עשויה לשנות ניסוחים ושדות.

## עובדות טכניות של גרסת Android

- אין חשבון משתמש.
- אין Android `INTERNET` permission.
- אין analytics, ads או SDK מעקב.
- אין `READ_CONTACTS`; איש קשר נבחר ב־system picker נקודתי או מוזן ידנית.
- אין `READ_SMS` / `RECEIVE_SMS`.
- אין מיקום או מיקרופון.
- אנשי המעגל, שיוכי 🟢🟡🔴, היעד האדום והעדפות נשמרים מקומית ומוצפנים ב־Android Keystore/AES-GCM.
- לצורך מניעת SOS כפול נשמרים שני ערכים טכניים לא־אישיים בלבד: זמן מונוטוני פנימי של Android ומונה האתחולים של Android. בזמן פעולה רגילה חלון ההגנה הוא 45 שניות; אחרי אתחול, כאשר שינוי boot count מוכיח שמדובר באתחול חדש, נשמר אותו חלון שמרני של עד 45 שניות מתחילת האתחול. הערכים אינם כוללים שם, מספר, מזהה איש קשר, הודעה או רמת רמזור ואינם מועברים מחוץ למכשיר. המימוש הנוכחי אינו כותב wall-clock timestamp; ערך legacy כזה מגרסאות פיתוח קודמות נקרא רק למיגרציה בטוחה ומוסר בעת רישום/ניקוי חדש.
- גיבוי אפליקטיבי חסום.
- `SEND_SMS` משמש רק ל־SOS בלחיצה אחת לאדם פרטי מדויק שהמשתמש בחר מראש.
- אם direct SMS אינו אפשרי, האפליקציה עוברת ל־SMS composer/חלופה בטוחה ואינה בוחרת יעד אחר.

## למה לא להצהיר אוטומטית “No data collected”

Google מגדיר Collection כמצב שבו נתוני משתמש מועברים מהאפליקציה מחוץ למכשיר. שליחת SMS ישירה באמצעות `SEND_SMS` מעבירה את תוכן ההודעה מחוץ למכשיר אל רשת הסלולר והנמען, אף שאין שרת של המוצר.

שני ערכי ההגנה למניעת כפילות אינם Collection: הם נשארים מקומיים, אינם מזהים אדם ואינם נשלחים למפתח או לצד שלישי.

לפי הגדרת Data Safety החיה שנבדקה ב־21.09.2026, `Collect` פירושו העברת נתונים מהאפליקציה אל מחוץ למכשיר. לכן direct SMS אינו יכול להיות מסווג כ־“No data collected”.

תשובת ההכנה הקנונית לגרסה הנוכחית היא:

- Category: **Messages**
- Data type: **SMS or MMS**
- Collected: **Yes**
- Required/Optional: **Optional / user-enabled**, משום שהמשתמש יכול לא להפעיל SEND_SMS ולהמשיך להשתמש באפליקציה במסלול composer/user-mediated
- Purpose: **App functionality**
- Sharing: **No — user-initiated action exception**, משום שההעברה לנמען הפרטי מתבצעת בעקבות פעולה מפורשת של המשתמש, לנמען שהוא בחר מראש ושאליו הוא מצפה שההודעה תועבר
- Encryption in transit: **Do not claim Yes for all collected data**; ה־SMS עובר דרך תשתית הסלולר ואין למוצר מנגנון end-to-end encryption משלו שמכסה את ההעברה

עדיין יש לקרוא את נוסח השדות המדויק ב־Play Console ביום ההגשה, אבל אין להשאיר את שאלת ה־Collection כלא־פתורה כל עוד ההתנהגות הנוכחית היא direct SEND_SMS.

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

אין מכירת מידע ואין שיתוף עם מפרסמים, analytics או שרת צד שלישי. הודעת SOS נשלחת רק לאדם שהמשתמש עצמו בחר מראש. לפי הנחיות Data Safety שנבדקו ב־21.09.2026, העברה לצד שלישי בעקבות פעולה ספציפית שהמשתמש יזם ושבה הוא מצפה באופן סביר לשיתוף אינה חייבת להיות מדווחת כ־Sharing. לכן תשובת ההכנה הקנונית היא **Sharing: No — user-initiated action exception** עבור direct SOS SMS לגרסה הנוכחית.

## Security practices

- Data encrypted on device: **Yes** — Android Keystore + AES-GCM עבור נתוני המעגל הפרטי.
- הזמן המונוטוני ומונה האתחולים למניעת כפילות הם מצב תפעולי מקומי לא־אישי ב־SharedPreferences פרטיים, ואינם מחליפים או מרחיבים את מאגר הנתונים האישיים המוצפן.
- Data encrypted in transit: היישום אינו מפעיל backend/HTTPS. SMS מועבר באמצעות תשתית הסלולר של המכשיר, ולכן אין לנסח כאילו האפליקציה מספקת הצפנת end-to-end ל־SMS.
- Users can request deletion: אין שרת ואין חשבון; המשתמש יכול למחוק את המעגל מתוך האפליקציה או להסיר את האפליקציה. יש לתאר זאת במדויק ולא להציג תהליך account deletion שאינו קיים.

## מקורות רשמיים לבדיקה ביום ההגשה

- https://support.google.com/googleplay/android-developer/answer/10787469
- https://support.google.com/googleplay/android-developer/answer/10144311
- https://support.google.com/googleplay/android-developer/answer/10208820

## Release gate

אין להגיש Data Safety עד ששלושת הדברים הבאים תואמים זה לזה מילה במילה ברמת המשמעות:
1. ההתנהגות בפועל של ה־APK/AAB החתום.
2. Privacy Policy הציבורית ובתוך האפליקציה.
3. Data Safety + SMS Permissions Declaration ב־Play Console.

כל שינוי עתידי בהרשאות, SDK, analytics, backend, crash reporting או שיתוף מידע מחייב פתיחה מחדש של ההצהרה.
