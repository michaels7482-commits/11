# רמזור SOS — הכרעות מחקר קנוניות — 2026-09-16

מטרת המסמך: למנוע חזרה על מחקר שכבר הוכרע ולתרגם ממצאים חיצוניים למסלול ביצוע אחד. מסמך זה אינו מחליף את `SOS_RC_STATE.json`, את מסמכי release truth או את Gates הקיימים; הוא מתעד הכרעות מהסבב הנוכחי בלבד.

כל דוח AI חיצוני הוא INPUT ולא Source of Truth. כל finding מקבל אחד מהמצבים: VERIFIED / PARTLY_VERIFIED / WRONG / DUPLICATE / ALREADY_CLOSED, ואז ADOPT / MODIFY / REJECT / PARK.

## ADOPT — נכנס למסלול

### 1. SEND_SMS — חריג Physical safety / emergency alerts
Google Play ממשיך לפרסם חריג מפורש ל־`SEND_SMS` עבור Physical safety / emergency alerts to send SMS, בכפוף לביקורת ואישור. המוצר שומר על scope צר: `SEND_SMS` בלבד למסלול SOS פרטי שנבחר מראש, ללא READ_SMS/RECEIVE_SMS/Call Log.

מקורות רשמיים ל־revalidation לפני כל הגשה:
- https://support.google.com/googleplay/android-developer/answer/10208820
- https://support.google.com/googleplay/android-developer/answer/9214102

החלטה: להשאיר `SEND_SMS` כחלק מפונקציונליות הליבה; לא להרחיב הרשאות בלי החלטת מוצר חדשה.

### 2. P4 signed provenance + independent no-rebuild verification
ה־build הקנוני נשאר `ci/android_candidate_build.sh`; אין מערכת build מקבילה.

לאחר canonical P4:
- permission-surface lock על ה־APK הממוזג;
- GitHub Artifact Attestation על ה־APK/AAB המדויקים כאשר מסלול public בטוח זמין;
- runner טרי מוריד את אותם artifacts, בודק SHA-256 ומבצע `gh attestation verify`;
- המאמת העצמאי אסור בבנייה מחדש.

### 3. Cross-worktree reproducibility
מחקר קלוד העלה חולשה תקפה: שני builds באותו worktree ובאותו path יכולים להסכים גם אם artifact מטמיע path או Git-state. לכן נוסף `ci/cross_worktree_reproducibility.sh`: build נוסף נעשה ב־detached worktree נפרד ובנתיב מוחלט שונה, דרך אותו `ci/android_candidate_build.sh`, ונדרש `CROSS_WORKTREE_REPRODUCIBILITY_PASS=1` לפני attestation.

### 4. T1 canonical receipt
T1 מקבל full commit SHA + full tree SHA מפורשים, מאמת clean tree לפני ואחרי static preflight, stale ignored binaries, submodules וזהות Git. אין SHA מחקר ישן כברירת מחדל.

### 5. SMS Unicode budget — Gate על ההודעה האמיתית, לא מגבלת UX שרירותית
ג׳מיני צדק עקרונית שעברית יוצאת ממסלול GSM-7 וצריך להיזהר מ־multipart. אבל המוצר אינו מוסיף כרגע GPS או טקסט מותאם למסלול direct one-press. `oneTapMessage` הקנוני קצר מ־70 UTF-16 code units. נוסף `tools/check_sms_payload_budget.py` שמכשיל אם ההודעה הישירה חוצה 70 או אם location behavior נכנס למסלול ללא review.

החלטה: אין מגבלת 40 תווים שרירותית ואין שינוי UX בגלל דוח חיצוני; מגנים על payload בפועל.

### 6. Dependency surface — lock עכשיו, verification-metadata רק לאחר bootstrap מבוקר
המחקר של ג׳מיני צודק ש־Gradle dependency verification הוא hardening שימושי, אבל יצירה אוטומטית של `verification-metadata.xml` על executor לא מהימן עלולה רק לקבע מצב שכבר נפרץ. כרגע הפרויקט אינו מכיל app dependency block, AGP נעול ל־8.11.1, ו־`FAIL_ON_PROJECT_REPOS` מופעל. נוסף `tools/check_dependency_surface.py` שמכשיל הכנסת dependencies/dynamic versions ללא review.

החלטה: verification-metadata = VERIFY/BENCHMARK אחרי executor מהימן; לא blocker מלאכותי ל־T1 היום.

### 7. Stage-0 / P6 pilot — עד 20 מכשירים
Limited Distribution ב־Android Developer Console הוא מסלול אפשרי ל־Stage-0 בלבד: חינם, עד 20 מכשירים, ללא government ID; נדרשים Google Account, 2-Step Verification, Google payments profile וכתובת קשר. הוא אינו תחליף להשקה ציבורית ואינו חוסם T1/P4/P5.

מקורות רשמיים:
- https://developer.android.com/developer-verification/guides/limited-distribution
- https://support.google.com/android-developer-console/answer/16640817

## ALREADY CLOSED / DUPLICATE

### Android 16 edge-to-edge + predictive back
כבר קיים `tools/check_android16_ui_readiness.py`: targetSdk 36, WindowInsets, איסור opt-out, ואיסור `onBackPressed`/`KEYCODE_BACK`. אין לפתוח משימה כפולה אלא אם הקוד משתנה.

### 16 KB / native library gate
ה־canonical build כבר נכשל אם מופיעה `.so` ללא review ומבצע `zipalign -P 16`. אין לפתוח משימה כפולה.

### Exact frozen RC / provenance inputs
`ci/assert_provider_checkout.sh` כבר דורש frozen RC full-SHA binding ומכשיל dirty checkout.

## REJECT — לא להכניס למוצר/תשתית

1. Direct visibility flip של Source-of-Truth repo — חסום עד `G-PUBLIC-PRIVACY` PASS + אישור מפורש.
2. שימוש ב־repo ציבורי של פרויקט אחר כ־SOS harness — אסור ערבוב פרויקטים.
3. `USE_FULL_SCREEN_INTENT` — לא calling/alarm; לא מבקשים כפתרון UX.
4. `SYSTEM_ALERT_WINDOW` / exact alarm כברירת מחדל — לא מוסיפים surface הרשאות כדי לעקוף background limits.
5. Green = technical readiness — שגיאת מודל מוצר. ירוק/צהוב/אדום הם רמות מצוקה של המשתמש, לא health status.
6. P5 `connectedCheck`/build חדש — P5 חייב לצרוך אותו APK שאושר ב־P4.
7. automatic second-SIM / automatic resend — אין retry/בחירת SIM חלופי שקטה; recovery מפורש בלבד.
8. GPS/location/torch/3-second long press/5-second cancel/auto-call למוקדים — לא requirement קנוני; PARK/REJECT עד product decision + threat/policy review.
9. UI שטוען "נמסרה ליעד" אחרי sent-callback — אסור. sent-callback מוכיח שהמערכת דיווחה על שליחה, לא delivery recipient.

## VERIFY / PARK

### Public build harness ייעודי
מועמד אפשרי: repository ציבורי קטן ונקי שמאפשר runner/attestation, אבל חייב להוכיח exact-private-RC provenance בלי לפרסם SoT ובלי להפוך למקור אמת מתחרה.

### Technical readiness indicator
אפשרי כרכיב נפרד מהרמזור; PARK עד לאחר T1/P4.

### Dual-SIM
`getDefaultSmsSubscriptionId()` נשאר המסלול הנוכחי ללא `READ_PHONE_STATE`. P6 חייב לבדוק פיזית dual-SIM/no-default/no-service. אין automatic SIM selection ללא צורך מוכח ומדיניות הרשאות חדשה.

## Project-boundary quarantine
הערות קלוד על Capacitor renderer death, S22, getUserMedia, MP3/WAV/MP4 export ו־Capacitor shared storage הן Studio Shmidt project facts/unknowns — לא SOS. הן אינן נכנסות ל־SOS requirements. רק העיקרון הכללי “סגור static blockers לפני physical run” מועבר כשיטת עבודה.

## Critical path לאחר ההכרעות

1. fresh static preflight PASS על integration tree.
2. קידום רק שינויים שעברו evidence ל־candidate.
3. T1 על commit+tree הקנוניים החדשים.
4. REFREEZE_READY → RC חדש עם full 40-char SHA.
5. P4 canonical build → same-worktree + cross-worktree reproducibility → permission receipt → artifact attestation → fresh-runner no-rebuild verify.
6. P5 על אותו APK, כולל 200% font scale/RTL/fallbacks ללא rebuild.
7. P6 על אותו APK במכשיר פיזי + SIM/carrier; Stage-0 עד 20 מכשירים.
8. רק לאחר physical acceptance עוברים ל־release/distribution הרחב.
