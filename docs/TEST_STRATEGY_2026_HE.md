# אסטרטגיית בדיקות 2026 — לא מחכים לקצה

עודכן: 12.09.2026

האסטרטגיה מותאמת לאפליקציית SOS קטנה ובעלת סיכון גבוה: מעט פונקציות, אבל כל כשל בניתוב/שמירה/הרשאה חשוב יותר ממספר פיצ'רים גדול.

## שכבה 0 — Static preflight, בכל שינוי

`python3 tools/preflight_all.py`

כולל:
- החלת תוכן הארגון וסנכרון Android/Web.
- Theme safety.
- Store Listing limits/truthfulness.
- Manifest ↔ Privacy ↔ Public Privacy ↔ Data Safety consistency.
- 77-point safety gate.
- Google Play target/16KB/DEX future readiness.

מטרה: לתפוס שגיאות זולות לפני Gradle ואמולטור.

## שכבה 1 — Build / Lint, לפני merge

- Debug build.
- Android Lint ללא error וללא baseline שמסתיר בעיה.
- API 36 target/compile.
- אין Native `.so` בלי review מפורש ל־16 KB.

## שכבה 2 — Feature / Emulator Smoke, לפני merge

ה־Smoke המלא בודק:
- התקנה ופתיחה.
- הוספת אדם ושמירה מוצפנת.
- סגירה/פתיחה ושחזור state.
- יעד 🔴 מדויק.
- הרשאת `SEND_SMS`.
- direct send כאשר קיימת סביבת SMS מתאימה.
- fail-safe לאותו יעד כאשר direct send אינו זמין.
- אין החלפה שקטה ואין מעבר לגוף רשמי.
- Dark Mode וטקסט גדול.

## שכבה 3 — Compatibility matrix, לפני Release Candidate

Workflow ידני: `Android Release Compatibility Matrix`.

גרסאות מייצגות:
- API 26 — minSdk.
- API 30 — Android ותיק נפוץ.
- API 33 — דור הרשאות/התנהגות ביניים.
- API 36 — Android העדכני וה־target הנוכחי.

בכל גרסה: install, launch, background/return, font 130%, dark mode וראיית screenshot.

## שכבה 4 — Application / real devices

לפחות:
- Samsung Galaxy עדכני עם SIM פעיל.
- Pixel או Android נקי/קרוב לנקי עם SIM פעיל.
- מכשיר Dual-SIM.

כאן בודקים את מה שאמולטור לא יכול להוכיח: שליחת SMS אמיתית, בחירת SIM/fallback, widget launcher אמיתי, reboot והרשאות יצרן.

## שכבה 5 — Release Candidate device-lab coverage

לפני הפצה ציבורית רחבה, היעד הוא כיסוי רחב במעבדת מכשירים:
- עד 8 טלפונים מייצגים כאשר זמינים.
- לפחות מכשיר אחד עם מסך/יצרן שונה מה־Samsung/Pixel הראשיים.
- Foldable/tablet נבדקים לפחות ל־install/launch/layout אם המוצר מופץ אליהם.

בדיקות מעבדה אינן מחליפות שני מכשירי SIM אמיתיים למסלול SMS.

## Performance / quality readiness

- ה־APK הירוק האחרון משמש baseline לגודל ו־DEX.
- כל artifact חדש נבדק ל־Native `.so` ולגודל DEX.
- אם DEX עובר 10MB, נדרש R8/optimization review לפני Release.
- ב־Release Candidate יש למדוד runtime memory במצב foreground, background ו־idle ולהשוות לבסיס; חריגה משמעותית דורשת root-cause לפני שחרור.
- ב־debug/RC יש להפעיל בדיקות StrictMode או כלי שקול כאשר הדבר אפשרי, כדי לזהות I/O או עבודה כבדה ב־main thread.

## כלל ראיות

לכל שכבה נשמרת ראיה: log, report, screenshot, artifact hash או checklist מכשיר. אין PASS על סמך 'נראה שעובד'.
