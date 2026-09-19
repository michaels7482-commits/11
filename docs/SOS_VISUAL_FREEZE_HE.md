# SOS רמזור — Visual Freeze למסך הראשי

תאריך: 2026-09-19

## מטרה
לסגור עכשיו את המראה הסופי של v1.0 כקונספט ומפרט, בלי לשנות את ה-APK הקנוני שעובר P5/P6.

## כיוון חזותי קנוני
- הרמזור הוא האלמנט המרכזי והברור ביותר.
- מבנה אנכי מרכזי המזכיר בית רמזור פיזי, אך רך ולא מאיים.
- שלוש רמות גדולות: ירוק / צהוב / אדום.
- עומק תלת-ממדי עדין בלבד: shadow רך, highlight עדין ופינות מעוגלות.
- צ'קלקת SOS קטנה, סטטית, אדום-כחול; ללא הבהוב וללא אנימציה.
- לכל רמה טקסט + אייקון; צבע לעולם אינו הסימן היחיד.
- לכל רמה איור אנושי מכבד ולא גרפי:
  - ירוק: דריכות קלה / נשימה / התייצבות.
  - צהוב: עומס עולה / הצפה / דריכות-יתר.
  - אדום: מצוקה חריפה / צורך בעזרה אנושית עכשיו.
- ללא נשק, אלימות, self-harm imagery או אסתטיקה צבאית.
- Light / Dark מלאים.
- Reduced Motion.
- תמיכה ב-font scale עד 200% ללא חיתוך פעולות הליבה.

## פלטה קנונית
- Surface: #F5F9FA
- Surface elevated: #FFFFFF
- Text primary: #102A3A
- Text secondary: #46606F
- Focus / primary accent: #0E416C
- Green: #289158
- Yellow: #EBB328
- Red: #BE2F2F
- Traffic housing: #22282D
- Beacon red: #C53F3F
- Beacon blue: #3477B6

## פערים שזוהו
1. Android colors.xml עדיין משתמש בגווני green/yellow/red שונים מה-theme הקנוני.
2. HomeActivity כבר מממש housing, beacon, כפתורי 104dp ו-Light/Dark, אבל האיורים האנושיים לכל רמה עדיין אינם מוטמעים.
3. מסמכי UI ישנים מזכירים 130% font scale, בעוד P5 הנוכחי בודק 200%; Release visual gate צריך להיות 200%.
4. Web theme אינו זהה לחלוטין ל-Android theme.
5. שכבת org-config/theme-he.json עדיין אינה מחוברת בפועל לכל רכיבי Android/Web.

## סדר עבודה
A. Visual Freeze עכשיו: לבחור קומפוזיציה, אייקונים/איורים, פלטה, טיפוגרפיה, beacon ועומק.
B. P5/P6 על ה-APK הקנוני הקיים נשארים ללא שינוי כדי לסגור baseline טכני.
C. לאחר Visual Freeze + baseline PASS: להטמיע UI בלבד בענף נפרד.
D. ליצור Final Visual RC חדש.
E. להריץ מחדש את שערי build/P4/P5/P6 על ה-Final Visual RC לפני public release.

## כלל שחרור
אין לפרסם v1.0 לציבור כמוצר סופי אם המראה הציבורי המאושר עדיין לא הוטמע ונבדק על אותו artifact שמוגש ל-Google Play.
