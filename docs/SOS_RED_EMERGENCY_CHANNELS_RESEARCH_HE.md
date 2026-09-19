# SOS רמזור — חקר ערוצי חירום לכפתור האדום

עודכן: 19.09.2026

## יעד
להגדיל את הסיכוי שאדם מהמעגל הפרטי יקבל התרעה במהירות כאשר המשתמש לוחץ 🔴, בלי להסתמך על ערוץ יחיד ובלי להבטיח יכולת שהפלטפורמה לא מאפשרת.

## החלטת מוצר
בזמן רגוע המשתמש יוכל לבחור מסלול:
- SMS
- WhatsApp מוכן
- SMS + WhatsApp
- התראת SOS באפליקציה לאיש קשר שהתקין והתחבר
- כל הערוצים הזמינים

ברירת המחדל המומלצת ל-RED היא "כל הערוצים הזמינים", אך שום יעד לא יוחלף אוטומטית.

## WhatsApp

### WhatsApp רגיל / WhatsApp Business app
Click to Chat מאפשר לפתוח צ'אט מדויק עם טקסט מוכן. הוא אינו נותן לאפליקציה חיצונית הרשאה ללחוץ Send בשם המשתמש.

לכן:
- אפשר לפתוח אוטומטית את הצ'אט המדויק וההודעה המוכנה.
- אי אפשר להציג זאת כ"הודעת WhatsApp נשלחה" עד שהמשתמש לוחץ Send.

### WhatsApp Business Platform / Cloud API
קיימת דרך server-side לשלוח הודעת WhatsApp אמיתית, אך זה מודל Business:
- ההודעה מגיעה ממספר העסק/שירות, לא מחשבון WhatsApp האישי של המשתמש.
- נדרש opt-in מפורש של הנמען.
- התחלת שיחה עסקית דורשת template מאושר.
- backend ואינטרנט נדרשים.
- תמחור עשוי לחול.
- Meta רשאית לאשר/לדחות templates ולשנות מדיניות.

מסקנה: אפשר לחקור אותו כערוץ נוסף בעתיד, אך הוא לא יהיה ערוץ ההצלה היחיד ולא יחליף SMS/Push.

## התראת SOS בתוך האפליקציה — המסלול הדומה לפיקוד העורף

אם גם איש הקשר מתקין SOS ומבצע pairing מראש:
1. מכשיר הנמען מקבל FCM token.
2. לחיצה 🔴 מייצרת אירוע SOS חתום/מזוהה ליעד המדויק.
3. backend מהימן שולח FCM HIGH priority.
4. מכשיר הנמען מציג ערוץ התראה HIGH:
   - צליל
   - רטט
   - heads-up
   - lock-screen notification
5. האפליקציה מחזירה ACK "האירוע הגיע למכשיר" כאשר אפשר, אך אינה טוענת שהאדם ראה/קרא.

FCM HIGH priority מנסה להעיר מכשיר ישן/ב-Doze לצורך התראה דחופה, אבל אינו SLA ואינו ערובה למסירה.

### Full-screen
Android 14+ מעניק Full Screen Intent אוטומטית בעיקר לאפליקציות alarm/calling. SOS אינו צריך להתחזות לשעון או לטלפון.
ברירת המחדל לכן:
- HIGH notification + sound + vibration.
- Full-screen רק אם המשתמש העניק Special Access והמסלול עומד במדיניות Play.
- תמיד fallback רגיל אם Full-screen אינו זמין.

### DND / הרשאות
Android 13+ דורש POST_NOTIFICATIONS.
המשתמש יכול לשנות/לכבות חשיבות, צליל ורטט של ערוץ ההתראה.
לכן במסך ההגדרה צריך להיות "בדיקת מוכנות איש קשר":
- האפליקציה מותקנת
- pairing תקין
- notifications enabled
- emergency channel importance HIGH
- sound/vibration פעילים
- backend/FCM registration קיים

אין להציג "מוכן" אם אחד מהתנאים הקריטיים חסר.

## מיקום אוטומטי ב-RED

אפשרי ומומלץ כאופציה מפורשת בזמן רגוע.

### עקרון פרטיות
- RED בלבד.
- opt-in מראש.
- foreground one-shot location.
- אין ACCESS_BACKGROUND_LOCATION.
- אין מעקב רציף.

### התנהגות בזמן אמת
ה-SOS הראשי יוצא מיד. GPS לעולם לא מעכב את ההודעה הראשית.

אם מיקום מתקבל בזמן:
- מצרפים coordinates + map link.

אם הוא מתקבל אחרי השליחה:
- Push/app alert: עדכון מיקום נוסף.
- SMS: follow-up רק אם המשתמש אישר מראש שגם הודעת מיקום נוספת מותרת.
- WhatsApp: מעדכנים את ההודעה המוכנה/פותחים prepared follow-up לפי מצב ה-UI.

אם אין מיקום:
- ההתרעה עדיין נשלחת.
- מציינים "מיקום לא זמין".
- אין החלפת יעד ואין ניסיון אינסופי.

אין צורך ב-Geocoding לכתובת; קואורדינטות וקישור מפה מונעים תלות באינטרנט מצד השולח.

## תכנון dispatch ל-RED

1. snapshot של היעד המדויק + duplicate guard.
2. fire primary alert מיד:
   - direct SMS אם מאושר וזמין.
   - App Emergency Push אם היעד paired.
   - WhatsApp prepared לפי בחירת המשתמש.
3. location one-shot במקביל, לא כחסם.
4. ACK לכל ערוץ בנפרד:
   - SMS requested / platform sent callback.
   - App alert accepted by backend / device ACK.
   - WhatsApp opened prepared בלבד, לא "sent".
5. אם ערוץ נכשל — עוברים לערוצים האחרים לאותו אדם, בלי יעד חלופי סמוי.

## עלויות
- FCM: Google מציגה Cloud Messaging כמוצר No-cost.
- SMS: עלות לפי חבילת הסלולר של המשתמש.
- WhatsApp prepared: אין תשלום של SOS; נדרש data/WhatsApp.
- WhatsApp Business Platform: pricing עשוי לחול; אין להניח חינם.
- backend ל-App Emergency Alert: חייב להיבחר בנפרד; FCM עצמו חינם אך שרת השליחה אינו "נעלם" ולכן יש לנהל גם עלות/פרטיות/זמינות.

## השלכות על הגרסה הציבורית
ה-APK הנוכחי אינו כולל INTERNET או LOCATION permissions.
הטמעת App Emergency Alert או Location ב-Final Visual RC תשנה:
- Manifest permissions
- Privacy Policy
- Data Safety
- Play declaration
- P4/P5/P6 artifact identity

לכן ההטמעה תתבצע רק ב-Final Visual RC חדש אחרי סגירת baseline P5/P6 הנוכחי, ואז תעבור מחדש את כל השערים.

## מקורות רשמיים שנבדקו
- WhatsApp Help — Click to Chat / prefilled message.
- WhatsApp Business Messaging Policy.
- Firebase Cloud Messaging — Android priority and receiving messages.
- Firebase Pricing — Cloud Messaging No-cost.
- Android Developers — Notification channels, HIGH importance, sound/vibration.
- Android Developers — Foreground / one-time location permissions.
- Google Play — Background location guidance.
- Google Play — Full-screen intent restrictions Android 14+.
- Google Play — SMS/Call Log permissions; Physical safety/emergency alerts eligible for SEND_SMS subject to review.
