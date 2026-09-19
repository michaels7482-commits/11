# SOS רמזור — Tooling Decision Matrix

עודכן: 2026-09-19

מטרה: להשתמש בכלים רק כאשר הם מקצרים Gate אמיתי, משפרים evidence, או מפחיתים עומס תפעולי. GitHub Issue #11 נשאר Source of Truth הנדסי; Linear הוא לוח ביצוע משני.

## NOW / קריטי

### scrcpy — P6 evidence helper
- תפקיד: mirror/control/record של Android פיזי דרך ADB.
- אין root.
- אין צורך באפליקציה מותקנת על המכשיר.
- אין חשבון/אינטרנט נדרש להפעלה מקומית.
- שימוש: ראיית UX/SIM/carrier בזמן P6.
- אינו מהווה לבדו הוכחת SMS delivery.

### Linear — execution board
- תפקיד: milestones, dependencies, status.
- אינו Source of Truth הנדסי.
- P5 הוא ה-In Progress היחיד עד PASS.

## AFTER P5 BASELINE / Final Visual RC

### Figma
- Visual Freeze, design system, accessibility review, editable layers.
- הקוד וה-runtime truth נשארים ב-GitHub.

### Maestro
- E2E UI regression על emulator/physical Android.
- נועד ל-Final Visual RC ול-regression, לא להחליף את חוזה P5 הקנוני.

### Firebase App Distribution
- הפצה לבודקים מהימנים לפני Play.
- מוצר No-cost לפי Firebase Pricing.
- tester onboarding / groups / download state.
- App Distribution אינו Source of Truth לארטיפקט.

### Firebase App Testing agent
- AI-guided tests דרך App Distribution.
- preview: default quota של 200 tests/month/project ללא עלות.
- שימוש: exploratory/regression על Final Visual RC.
- לא מתקבל כהוכחת P5 same-APK אלא אם exact-installed-artifact identity מוכחת בנפרד.

### Flank
- runner מקבילי ל-Firebase Test Lab.
- שימוש עתידי רק כאשר Firebase/GCP auth מחובר.
- לא מפעילים כרגע כי auth אינו קיים והמסלול הקריטי הוא local P5.

## SECURITY / לפני Play

### MobSF
- static/dynamic mobile security analysis.
- local/CI capable.
- ממצאים מפורשים כ-evidence, לא PASS אוטומטי.

### OWASP MASVS / MASTG / MASWE
- MASVS הוא benchmark האבטחה הקנוני שלנו.
- MobSF findings ימופו ל-MASVS/MASTG.
- קבוצות רלוונטיות: STORAGE, CRYPTO, AUTH, NETWORK, PLATFORM, CODE, RESILIENCE, PRIVACY.
- לפני Play נדרש דו"ח פערים ולא רק "scan completed".

### Google play-policy-insights
- Skill רשמי של Android/Google שהוכן כבר במסלול Play.
- audit policy לפני submission.

## DISTRIBUTION / Play

### fastlane supply — SELECTED
- שימוש רק לאחר initial Play Console upload + service account.
- metadata/screenshots/AAB/track automation.
- נשאר מחוץ ל-baseline P5/P6.

### Gradle Play Publisher — NOT SELECTED AS PRIMARY
- יכולות חזקות ואינטגרציה Gradle-native.
- נכון ל-2026 הפרויקט מצהיר maintenance mode.
- לכן fastlane נשאר primary automation; GPP יישמר fallback בלבד.

### Google Play Pre-launch Report
- gate אחרי upload.
- Stability / compatibility / performance / accessibility.

### Android Vitals
- production crash/ANR quality signal ללא SDK tracking נוסף.

## PRIVACY DECISION

לא מוסיפים PostHog/analytics SDK, Firebase Analytics או כלי tracking אחר ל-v1 רק "כדי שיהיו נתונים".
כל telemetry חדש דורש:
- צורך מוצרי ברור;
- privacy review;
- Data Safety update;
- opt-in/retention policy לפי הצורך.

## ECONOMIC RULE

- no-cost/free tier מועדף.
- אין card/PAYG/Blaze/paid plan בלי review כלכלי ואישור מפורש של מיכאל.
- Firebase App Distribution/FCM הם no-cost; Test Lab quotas מוגבלים; backend/Functions/Run יכולים לדרוש billing.


### Superdesign — SELECTED FOR VISUAL EXPLORATION
- תפקיד: שלב exploration לפני Visual Freeze.
- יתרון: infinite canvas, כמה כיווני UI/flows במקביל, design-system extraction מה-codebase, comparison בין מודלים/וריאציות.
- Figma נשאר מקום ה-Final Visual Freeze וה-design system המאושר.
- GitHub נשאר Source of Truth לקוד/runtime.
- Superdesign אינו release gate ואינו מעכב P5/P6.
- בדיקת 2026-09-19: ה-skill מותקן והחיבור קיים, אבל CLI preflight דרך `npx --yes @superdesign/cli@latest` timed out פעמיים בסביבת ChatGPT הנוכחית. אין retries נוספים היום; חוזרים אליו כאשר CLI execution זמין.
