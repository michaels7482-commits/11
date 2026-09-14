# אסטרטגיית בדיקות 2026 — לא מחכים לקצה

עודכן: 14.09.2026

האסטרטגיה מותאמת לאפליקציית SOS קטנה ובעלת סיכון גבוה: מעט פונקציות, אבל כל כשל בניתוב/שמירה/הרשאה חשוב יותר ממספר פיצ'רים גדול. עיקרון חדש: לא מחכים ל־SIM כדי לבצע בדיקות פיזיות שאינן תלויות ב־carrier.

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
- direct send רק כאשר סביבת הבדיקה מתאימה לכך; אין להסיק carrier truth מאמולטור.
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

## שכבה 4 — P4 exact-artifact build truth

לפני מעבר למכשיר כלשהו, אותו APK חייב להיות קשור ל־exact frozen RC ולעבור באותה ריצה:
- result PASS;
- build log לא ריק;
- `REPRODUCIBILITY_PASS=1`;
- `ARTIFACT_VERIFICATION.json` schemaVersion 3;
- Build Tools 36.0.0;
- APK signature verified;
- zipalign16k PASS;
- no unexpected native `.so`;
- SHA-256;
- AAB unsigned verified ו־playUploadReady=false.

אין להחליף APK בין שכבות בלי source/hash linkage מפורש.

## שכבה 5 — Physical baseline, לא מחכים ל־SIM

### 5A — Local ADB bridge
`SOS_FINISH_NOW.cmd` מפעיל אוטומטית לאחר P4 את `tools/post_p4_device_smoke.ps1`.

ה־bridge:
- לא נוגע במכשיר לפני אימות P4 + reproducibility + hash;
- מעדיף מכשיר פיזי יחיד על אמולטור;
- מתקין ומפעיל את ה־APK המאומת;
- בודק package/version/target ומאפייני מכשיר;
- במכשיר פיזי אוסף screenshot, meminfo ו־logcat שמוגבל ל־PID האפליקציה;
- אינו שולח SMS, אינו משנה הרשאות ואינו מסיר אפליקציה/נתונים אוטומטית;
- אינו מציג physical baseline כ־P6.

### 5B — Firebase Test Lab / Device Streaming
כאשר יש authorization קיים, השתמש במסלול Spark ללא עלות כדי לקדם physical coverage:
- עד 5 physical-device test runs ביום ב־Test Lab Spark;
- Robo test יכול לעבוד עם APK בלבד;
- Device Streaming Spark כולל 30 דקות no-cost בחודש ומספק מכשירים פיזיים דרך Android Studio/ADB over SSL.

מתאים ל־install/launch/navigation/layout/crash/state/permission-denied/manufacturer coverage. אינו carrier/SIM authority.

### 5C — Samsung Remote Test Lab
כאשר יש authorization קיים:
- 20 credits ביום;
- credit אחד = 15 דקות;
- מינימום reservation 30 דקות;
- Galaxy אמיתי, install/run, real-time control ו־Remote Debug Bridge/ADB.

ה־RTL עובד ברשתות Wi-Fi ייעודיות, ולכן הוא physical Samsung evidence אך לא carrier/SIM evidence.

## שכבה 6 — Live SIM / carrier acceptance — שער שחרור נפרד

לפחות:
- Samsung Galaxy עדכני עם SIM פעיל.
- Pixel או Android נקי/קרוב לנקי עם SIM פעיל.
- מכשיר Dual-SIM.

כאן בודקים את מה ששום מעבדה/אמולטור אינה מוסמכת להוכיח: שליחת SMS אמיתית, callback מול carrier, no-service, בחירת SIM/fallback, default/no-default subscription, explicit resend, reboot duplicate guard והיעדר שליחה כפולה.

כל live SMS test מבוצע רק לנמען בדיקה שנתן הסכמה מראש. שום harness אוטומטי אינו לוחץ RED או שולח SMS בשם הבודק.

## שכבה 7 — Release Candidate device-lab breadth

לפני הפצה ציבורית רחבה, היעד הוא כיסוי רחב במעבדת מכשירים:
- עד 8 טלפונים מייצגים כאשר זמינים.
- לפחות מכשיר אחד עם מסך/יצרן שונה מה־Samsung/Pixel הראשיים.
- Foldable/tablet נבדקים לפחות ל־install/launch/layout אם המוצר מופץ אליהם.

בדיקות מעבדה אינן מחליפות live-SIM acceptance.

## Parallelization / שיטת זרועות

אחרי P4 APK ראשון אין סיבה לסדרה לינארית איטית. פותחים במקביל רק זרועות בלתי תלויות:
- זרוע A: local physical ADB baseline;
- זרוע B: Firebase physical/streaming coverage אם authorization קיים;
- זרוע C: Samsung RTL coverage אם authorization קיים;
- זרוע D: evidence consolidation / screenshots / logs / hash binding;
- זרוע E: הכנת P6 live-SIM matrix וה־oracle לכל תרחיש.

כל זרוע מסתיימת ב־PASS/FAIL/SKIP עם authority מפורש. אין לאחד `remote physical`, `emulator` ו־`live SIM` לאותו PASS.

## Performance / quality readiness

- ה־APK הירוק האחרון משמש baseline לגודל ו־DEX.
- כל artifact חדש נבדק ל־Native `.so` ולגודל DEX.
- אם DEX עובר 10MB, נדרש R8/optimization review לפני Release.
- ב־Release Candidate יש למדוד runtime memory במצב foreground, background ו־idle ולהשוות לבסיס; חריגה משמעותית דורשת root-cause לפני שחרור.
- ב־debug/RC יש להפעיל בדיקות StrictMode או כלי שקול כאשר הדבר אפשרי, כדי לזהות I/O או עבודה כבדה ב־main thread.

## כלל ראיות

לכל שכבה נשמרת ראיה: log, report, screenshot, artifact hash או checklist מכשיר. אין PASS על סמך 'נראה שעובד'. כל receipt חייב לומר מה הוא מוסמך להוכיח ומה במפורש לא נבדק.
