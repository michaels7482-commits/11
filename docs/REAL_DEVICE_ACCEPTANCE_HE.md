# קבלת גרסה על מכשיר אמיתי — Android

עודכן: 14.09.2026

המטרה של המסמך היא למנוע מצב שבו APK שעבר Build ואמולטור מופץ בלי בדיקה אמיתית של מסלול ה־SOS, ובמקביל למנוע מצב הפוך שבו מחכים ל־SIM כדי לבצע בדיקות פיזיות שאפשר כבר לבצע על מכשיר אמיתי מרחוק.

## סדר הראיות החדש — לא לערבב סמכויות

### P5-R — מכשיר פיזי אמיתי, ללא סמכות carrier/SIM
לאחר P4 PASS על APK מדויק מותר ורצוי להתקדם מיד ל־physical baseline גם בלי SIM מקומי:

1. `SOS_FINISH_NOW.cmd` מפעיל לאחר P4 את `tools/post_p4_device_smoke.ps1`.
2. ה־bridge מאמת קודם את ראיות P4: `result=PASS`, `REPRODUCIBILITY_PASS=1`, build log לא ריק, `ARTIFACT_VERIFICATION.json` schema 3, Build Tools 36.0.0, zipalign16k PASS, AAB unsigned verified, playUploadReady=false, ו־SHA-256 של ה־APK.
3. אם קיים ADB מורשה, הוא מעדיף מכשיר פיזי יחיד על אמולטור, מתקין רק את ה־APK המאומת, מאמת package/version/target, מפעיל את Launcher ואוסף ראיות ממוקדות.
4. במסלול זה אין שליחת SMS, אין שינוי הרשאות ואין מחיקה אוטומטית של אפליקציה/נתונים. אם חתימה קודמת מונעת install, נכשלים-סגור ולא מסירים נתונים בשקט.
5. במכשיר פיזי נשמרים device identity לא-רגיש, מצב SIM טכני בלבד, multi-SIM config, device features, meminfo, screenshot של האפליקציה ו־logcat שמוגבל ל־PID של האפליקציה. מספר טלפון אינו נאסף; serial אינו נשמר גולמי ב־JSON.
6. תוצאת `PHYSICAL_BASELINE_PASS` מוכיחה install/launch/physical-device execution בלבד. היא לעולם אינה מוכיחה SMS/carrier/dual-SIM dispatch.

אם אין ADB או אין מכשיר מורשה, ה־bridge מסמן SKIP/PENDING ללא false PASS ו־P4 נשאר תקף.

### P5-R2 — מעבדות מכשירים פיזיים ללא תשלום
לאחר APK ראשון, ואם אין מכשיר מקומי זמין, פותחים coverage פיזי במקביל ולא מחכים ל־P6:

**Firebase Test Lab — Spark**
- מסלול no-cost רשמי כולל עד 5 הרצות בדיקה ביום על מכשירים פיזיים.
- Robo test דורש רק APK של האפליקציה ואינו מחייב test APK.
- מתאים ל־install/launch, navigation, crash, layout, screenshots/video/logs ורגרסיות UI.
- אינו מקבל סמכות ל־carrier/SIM acceptance.

**Android Device Streaming — Firebase Spark**
- מסלול Spark כולל 30 דקות no-cost לכל פרויקט בחודש.
- מדובר במכשירי Android פיזיים מרוחקים; לאחר reservation ניתן לעבוד מ־Android Studio וגם דרך ADB over SSL.
- מתאים לבדיקות אינטראקטיביות של launch/layout/rotation/back/permission-denied/state ו־manufacturer behavior.
- דורש Firebase project והרשאת Google מתאימה; אם אין חיבור קיים, זהו AUTH_REQUIRED ולא כשל קוד.

**Samsung Remote Test Lab**
- זמין ללא תשלום למשתמש Samsung Developer.
- המדיניות הרשמית נותנת 20 credits ביום; credit אחד = 15 דקות; מינימום reservation הוא 30 דקות.
- מאפשר התקנה והרצה על Galaxy אמיתי, שליטה בזמן אמת ו־Remote Debug Bridge/ADB.
- מכשירי RTL מחוברים לרשתות Wi-Fi ייעודיות; לכן המסלול מצוין ל־Samsung hardware/UI/One UI/16KB/device behavior, אך אינו ראיית carrier/SIM dispatch.

### P6-SIM — סמכות השחרור למסלול SMS
רק מכשיר פיזי עם SIM/carrier אמיתי יכול לסגור את שערי השליחה. מעבדה מרוחקת, אמולטור, Firebase physical או Samsung RTL אינם מחליפים זאת.

יש לבצע לפחות:
- Samsung Galaxy עדכני עם SIM פעיל.
- Pixel או מכשיר Android נקי/קרוב לנקי עם SIM פעיל.
- לפחות תרחיש Dual-SIM אחד.
- לפחות מכשיר/אמולטור Android 15 ומכשיר/אמולטור Android 16 לבדיקת edge-to-edge ו־predictive back.

## בדיקות חובה
1. התקנה נקייה ופתיחה ראשונה ללא קריסה.
2. הוספת כמה אנשי קשר ידנית ושמירה.
3. שיוך כמה אנשים לאותה רמת 🟢 / 🟡 / 🔴.
4. סגירת האפליקציה ופתיחה מחדש — האנשים והשיוכים נשמרים.
5. Home → חזרה לאפליקציה, lock/unlock ו־rotation — state נשמר.
6. בדיקת 🟢, 🟡 ו־🔴 והודעות מוכנות.
7. אימות שקווים רשמיים אינם מקבלים לחיצת רמזור פרטית.
8. בחירת יעד SOS מפורש לרמת 🔴 גם כאשר יש כמה אנשים באדום.
9. אישור `SEND_SMS` ובדיקת SOS בלחיצה אחת עם SIM פעיל, בתיאום מראש עם נמען הבדיקה.
10. אימות שהאפליקציה מציגה הצלחה רק לאחר callback של מערכת ה־SMS, בלי לטעון שהנמען קרא את ההודעה.
11. שלילת הרשאת `SEND_SMS` ובדיקה שהמערכת עוברת למסלול SMS מוכן/חלופה לאותו יעד ולא בוחרת אדם אחר.
12. בדיקה ללא קליטה או כאשר שליחה נכשלת — אין שליחה כפולה אוטומטית ויש חלופה ברורה.
13. Dual-SIM עם SIM ברירת מחדל — השליחה משתמשת בברירת המחדל שהמשתמש הגדיר.
14. Dual-SIM ללא SIM ברירת מחדל / “Ask every time” — אין ניחוש של קו ואין שליחה דרך slot אקראי; יש fallback בטוח לאותו אדם.
15. הוצאת SIM / מצב ללא שירות לאחר שהוגדר יעד — אין שינוי יעד ואין הודעת הצלחה כוזבת.
16. הפעלה מחדש של המכשיר ולאחריה בדיקת הווידג׳ט.
17. שינוי/מחיקת יעד ה־SOS — הווידג׳ט לא מחליף אותו בשקט באדם אחר.
18. מצב כהה, גודל טקסט 130%+, RTL ו־TalkBack.
19. כל יעד מגע ראשי נשאר נוח ללחיצה ולא נחתך; אין תלות בצבע בלבד.
20. נעילת מסך/פתיחה מחדש ובדיקה שלא מוצג מידע אישי מיותר במסך האחרון.
21. Android 15/16 עם ניווט מחוות: התוכן, הרמזור וכפתורי התמיכה אינם מוסתרים מתחת ל־status/navigation bars.
22. Android 15/16 עם 3-button navigation: התוכן התחתון נשאר מעל סרגל הניווט.
23. מכשיר עם display cutout / punch-hole: כותרות ופקדי חירום נשארים בתוך safe area.
24. לאחר עריכת איש קשר/הודעה שגורמת ל־MainActivity לבנות מחדש את המסך, חזור לראש ולתחתית ואמת שה־safe-area insets עדיין קיימים — זהו regression test לחיבור ה־WindowInsets הקבוע ל־`android.R.id.content`.
25. מחוות Back ב־Android 16: חזרה מדיאלוגים/מסכים אינה נתקעת ואינה מיירטת `onBackPressed` ישן; אין שבירת predictive back.
26. בדיקת API 36/Android העדכני בנוסף לגרסאות מייצגות ישנות יותר.
27. reboot duplicate guard: לאחר אתחול מוכח, grace הוא 45 שניות בלבד; אין direct resend אוטומטי מתוך callback רקע.
28. WhatsApp: success אוטומטי רק אם WhatsApp/Business מותקן ונפתח; browser/handler הוא user-mediated fallback בלבד ואינו false-success.
29. `SmsSentReceiver` ברקע אינו מנקה duplicate guard, אינו שולח ואינו מנסה SMS; הראיה חייבת להיות `GUARD_RETAINED=1`.
30. תיעוד screenshot/log/תוצאת PASS לכל תרחיש מרכזי.

## חלוקת עבודה כדי לא לחכות

מיד אחרי P4:
- local ADB bridge אם מכשיר מורשה כבר מחובר;
- Firebase/Samsung physical coverage במקביל כאשר authorization קיים;
- הכנת evidence bundle ל־P6 בלי לשנות source bytes.

רק הבדיקות שתלויות במציאות סלולרית נשארות ל־P6: direct SMS success/failure, callback carrier behavior, no-service, single/dual SIM, default/no-default subscription ו־explicit resend.

אין לשנות source לאחר APK ראשון רק כדי להרחיב coverage. אם physical test חושף root cause מוצרי אמיתי, חוזרים ל־candidate, מתקנים, יוצרים RC חדש ורק אז בונים מחדש.

## Performance sanity check

במכשירי RC יש למדוד לפחות פעם אחת:
- זיכרון foreground לאחר פתיחה ושימוש בסיסי.
- זיכרון background לאחר מעבר Home.
- חזרה ל־foreground בלי state loss.
- שאין קפיצת זיכרון חריגה לאחר מספר מחזורי פתיחה/סגירה.

המדידה היא pre-release sanity check ואינה תחליף ל־Android Vitals לאחר פרסום.

## תנאי מעבר
גרסה מיועדת להפצה רחבה רק כאשר:
- `Static Product Preflight` ירוק.
- P4 Android APK+AAB עבר על exact source SHA עם reproducibility ו־artifact verification.
- `Product Release QA Gates` ירוק כולל 77/77 ו־Lint.
- `Android 16 UI Readiness` ירוק.
- `Android Emulator Smoke` ירוק.
- `Android Release Compatibility Matrix` עבר על API 26/30/33/36 לפני Release Candidate.
- כל השערים מתייחסים לאותו commit או לאותו artifact source commit.
- ה־APK שנבדק אומת עם `aapt2 dump badging` לזהות `app.lomehakim.sos`, version 1.0.0, minSdk 26, targetSdk 36 והרשאות merged-manifest הצפויות בלבד.
- חתימת ה־APK נבדקה באמצעות `apksigner verify`.
- physical baseline מתועד, ובנפרד live-SIM/carrier acceptance מתועד כ־PASS.
- מספרי התמיכה אומתו מחדש מול המקורות הרשמיים.
- נוסחי התמיכה אושרו על ידי בעל תפקיד מקצועי של הגוף המפיץ.
- Privacy Policy, Data Safety, Store Listing והרשאות ה־APK/AAB עקביים.
- ל־Google Play: ה־AAB נחתם ב־upload key שמור מחוץ למאגר, ו־Play App Signing מוגדר. אין לשמור keystore או סיסמאות בקוד/CI לא מוגן.

## כלל עצירה
אם בדיקת SOS אמיתית אינה חד־משמעית, אין לסמן את הגרסה כמוכנה. מתקנים, בונים מחדש ומריצים את כל השערים שוב על אותו commit. Remote physical PASS לבדו לעולם אינו P6-SIM PASS.
