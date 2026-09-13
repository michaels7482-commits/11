# SOS — מקור אמת לשחרור

עודכן: 13.09.2026

מסמך זה הוא מקור האמת התפעולי לפרויקט „לא מחכים לקצה”. קוד וראיות Build קודמות לכל ניסוח במסמך.

## 1. מועמד הבנייה הפעיל

- מאגר: `michaels7482-commits/11`
- ענף פעיל: `candidate/sos-integrated-2026-09-12`
- HEAD שנמשך ואומת בתחילת reconciliation זה: `b9129ba9f506a6db83bfe2ebb2ae2b03e92746ad`.
- כלל מחייב: הערך לעיל הוא snapshot תיעודי בלבד. בכל ריצה יש למשוך HEAD טרי מהענף; אם נוצר SHA חדש הוא גובר מיד על snapshot זה.
- בסיס Release Readiness היסטורי: `759deb9b5c274284e6cdb5b2ced5712cec942289` (PR #4). הוא אינו המועמד הפעיל.

המועמד הנוכחי כולל, בין היתר:
- one-press RED עם יעד פרטי מדויק שנבחר מראש.
- `QuickHelpActivity`: אותה פעולה מנסה SMS ישיר כאשר התנאים מאפשרים ופותחת WhatsApp מוכן לאותו יעד/מסר; אין החלפת יעד אוטומטית.
- callback SMS חד-פעמי ו-immutable.
- fail-closed לכשל קריאת SecureStore/Keystore.
- Home ממוקד ונגיש, Theme/Content/Store config-first.
- quarantine לקווי תמיכה שלא אומתו ישירות.
- ריבוי אנשים ללא תקרת 8.
- canonical preflight, 77 gate, Android 16/Play readiness, contact/secure-store/one-press gates.
- `ci/android_candidate_build.sh` כ-entrypoint provider-neutral ל-APK+AAB ולבדיקות artifact.
- ניקוי fail-closed של artifacts ישנים/חלקיים כך ש-run כושל אינו משאיר APK/AAB שניתן לטעות ולייחס ל-HEAD החדש.

אין למזג ל-`main` ואין לקרוא למועמד Release עד evidence טרי במסלול שעובד בפועל.

## 2. מצב P0–P4 נכון ל-13.09.2026

### P0 — Source of Truth / Reconciliation
PASS תיעודי: הענף הקנוני ו-HEAD נמשכו מחדש בתחילת הסבב. snapshot זה עודכן ל-`b9129ba9f506a6db83bfe2ebb2ae2b03e92746ad`; בכל סבב עתידי יש למשוך שוב HEAD ולא להסתמך על הערך הכתוב כאן.

### P1 — one-press safety
הקוד הנוכחי מיישם exact RED target + SMS attempt + WhatsApp prepared לאותו יעד/מסר, SecureStore fail-closed, no-default-SIM detection, timeout ללא SMS כפול, ו-PendingIntent callback חד-פעמי. `tools/check_one_press_contract.py` הוא gate מחייב לפני build.

### P2 — Home/accessibility
נשאר כפוף ל-theme/focused-home/org-sync gates על exact HEAD.

### P3 — static gates
`python3 tools/preflight_all.py` נשאר שער יחיד לפני build. אין PASS חדש לרשום ללא execution evidence על אותו SHA.

### P4 — current-head APK + AAB
GitHub Actions run `34732988139` הופעל על `b9129ba9f506a6db83bfe2ebb2ae2b03e92746ad` והסתיים failure לפני הקצאת execution steps. סיווג: `INFRASTRUCTURE/QUOTA`, לא CODE ולא BUILD-TOOLCHAIN. אין artifact current-head תקף מהריצה הזאת.

Floot נבדק מחדש ב-13.09.2026: plan `free`, native builds used `0`, remaining `2`, reset חודשי `2026-10-01T00:00:00Z`. הפרויקט המחובר אינו checkout של repo SOS הקנוני ולכן נשאר HOLD; אין לצרוך build allowance על מוצר/package אחר. זמינות allowance אינה ראיית build.

בדיקת connectors/builders בסבב זה לא מצאה חיבור ישיר ל-CircleCI/Buildkite/GitLab/Codemagic שמסוגל לקחת את ה-private repo באותו SHA דרך הסביבה הנוכחית. לכן אין להעמיד פנים שמסלול failover הופעל; ממשיכים לחפש מסלול חינמי שמוכיח checkout לאותו SHA ומריץ את `ci/android_candidate_build.sh` ללא כרטיס/תשלום/public repo.

## 3. הראיה ההיסטורית האחרונה לפני חסם GitHub Actions

על `33305fdaac7c100cceed3a5fde667fa74200766a`:
- `Build Android APK` עבר.
- `Android Emulator Smoke` עבר.
- 77/77 וכל שערי הבטיחות לפני Lint עברו.
- Android Lint עצר על שתי שגיאות `windowLightNavigationBar` עבור `minSdk=26`.

ב-`759deb9...` תוקנו קבצי styles כך שהמאפיין קיים ב-`values-v27` / `values-night-v27` בלבד. ראיות אלה היסטוריות בלבד ואינן מחליפות current-head evidence.

## 4. סיווג חסם התשתית

`runner_id=0/NULL` / אפס Steps / `steps=null` / no logs / no runner = `GITHUB INFRASTRUCTURE/QUOTA`, לא `CODE FAILURE`.

כלל קבוע:
1. לא לבצע retries עיוורים.
2. לא לתקן קוד בלי evidence שהקוד נכשל.
3. לעבור לפי `docs/FREE_ANDROID_BUILD_FAILOVER.md` למסלול חינמי שמסוגל checkout לאותו SHA ולהריץ `bash ci/android_candidate_build.sh`.
4. להמשיך עבודה שאינה תלויה ב-runner רק אם היא פותרת blocker P0–P4 או סיכון release מהותי.

## 5. ניהול תוכן ומראה

מקורות הניהול:
- `org-config/content-he.json`
- `org-config/theme-he.json`
- `org-config/store-listing-he.json`

מנהל עתידי רשאי לשנות תוכן, מיתוג, צבעים ופרטי הפצה במסגרת Gates. Theme אינו רשאי לשנות אנשי קשר פרטיים, יעד SOS, ניתוב 🟢/🟡/🔴, SEND_SMS, fallback, הצפנה או מספרי חירום.

## 6. Build / artifact truth

פקודת build אחידה: `bash ci/android_candidate_build.sh`.

לפני build חובה same-HEAD:
`apply_org_config → apply_home_config → apply_theme_config → check_generated_sources_clean → check_org_sync → support verification → theme/focused-home/operator-editability/store/policy → Google Play SEND_SMS gate → contact/secure-store/one-press → release_gate_77 → Android16 UI → Play readiness`.

Exit P4 דורש על exact current HEAD:
- APK אמיתי ולא ריק.
- AAB אמיתי ולא ריק.
- `SOURCE_COMMIT=HEAD`.
- build status PASS + log.
- Android Lint PASS.
- APK identity/SDK/permissions/signature verification.
- SHA256 ל-APK+AAB.
- `.so` חדש = review מפורש; 16KB zipalign כאשר הכלי זמין.
- אחרי APK ראשון: reproducibility run עם `SOS_VERIFY_REPRODUCIBLE=1` כאשר toolchain דטרמיניסטי.

## 7. תנאי Release מחייבים

Release ציבורי אסור עד:
1. Build טרי PASS על המועמד המאוחד.
2. canonical preflight PASS כולל one-press/contact/fail-closed/Privacy/Store/Theme/Policy.
3. Android Lint PASS.
4. Emulator/Smoke PASS על אותו source commit/artifact.
5. Samsung/Pixel אמיתי עם SIM, כולל SEND_SMS allow/deny, no service/failure/timeout, dual-SIM/no-default, WhatsApp standard/business/absent ו-restart/widget.
6. אין החלפת יעד שקטה.
7. אימות מחדש של מספרי הסיוע לפני הפצה.
8. התאמה בין Manifest, Privacy, Data Safety, Store Listing והצהרת SEND_SMS.
9. compile/target SDK 36 וחתימת Release יציבה; AAB חתום ומוכן ל-Play.
10. אם Google Play דוחה חריג SEND_SMS: אין עקיפה; עוברים למסלול Play-safe עם prepared message.

## כלל עליון

הוכחה לפני הכרזה. חסם של ספק אינו חסם של הפרויקט. אין להעביר למיכאל ניהול CI/Gradle/YAML/billing; אם פעולה פיזית שלו באמת בלתי נמנעת, מחזירים פעולה אחת בלבד.
