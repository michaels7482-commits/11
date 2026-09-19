# SOS רמזור — Backend / עלות / אמינות ל-Trusted Responders

עודכן: 19.09.2026

## עקרון
ערוץ Push לא מחליף SMS. הוא ערוץ מקביל נוסף שמגדיל את סיכויי ההגעה לאדם אמיתי.

## שכבות

### FCM
Firebase Cloud Messaging מוגדר על ידי Google כמוצר ללא עלות.
שימוש: מסירת RED למכשיר paired.

### Firestore
מתאים לאחסון מינימלי של:
- pairing ids
- responder registration
- FCM token metadata
- emergency event state
- ACK state

במסלול no-cost קיימות מכסות יומיות/חודשיות; יש להישאר בתוך payload מינימלי ולמחוק/לאנונם אירועי חירום לפי policy.

### Cloud Functions / Cloud Run
הפונקציה ששולחת Push server-side עלולה לדרוש Blaze / Cloud Billing בהתאם למוצר ולמסלול שנבחר.

כלל ניהול:
- אין להוסיף כרטיס/Blaze אוטומטית.
- לפני מעבר למסלול בתשלום יש להציג למיכאל עלות, free tier, cap ו-fallback.
- אין לבנות מערכת חירום שתפסיק בפתאומיות בגלל quota בלי ניטור.

## MVP ללא עלות קבועה
1. Firebase project על Spark.
2. FCM.
3. Firebase App Check.
4. Firestore במכסה החינמית.
5. backend sender: ייבחר רק לאחר בדיקה אם נדרש Blaze. אם כן, אין activation production לפני אישור כלכלי מפורש.

## Production reliability
לפני Public RED network:
- health check.
- queue/idempotency.
- unique eventId.
- retry policy מוגבל.
- TTL לאירוע רק אם המוצר/מסלול תומך בכך בלי להכניס billing לא צפוי; אחרת cleanup ידני/מתוזמן במסלול מאושר.
- duplicate suppression.
- metrics ללא תוכן אישי.
- alert on backend failure.
- fail open לערוצים האחרים: SMS / WhatsApp prepared.

## תקציב
- FCM: 0 לפי Firebase Pricing.
- Firestore: free quota קיימת; שימוש מעבר למכסה דורש billing.
- Cloud Functions: גישה מלאה דרך Blaze; קיימת free tier אך Blaze הוא pay-as-you-go.
- Cloud Run: free tier קיים, אך דורש Cloud Billing ומחויב מעבר למכסה.
- SMS: לפי מפעיל הסלולר של המשתמש.
- WhatsApp Business Platform: תמחור עשוי לחול.
- Partner responder organization: עלול לבקש הסכם/מימון תפעולי; יש לברר לפני הצגה לציבור.

## החלטה
ברירת המחדל לשלב הראשון:
- לא להפעיל billing.
- לא להפעיל backend production חיצוני לפני שיש מסלול עלות/מכסה/ניטור.
- להכין architecture כך שהמעבר ל-backend מאושר לא יחייב שינוי לוגיקת RED עצמה.
