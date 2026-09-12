# SOS Android — Zero-cost build failover matrix

עודכן: 12.09.2026

מטרה: לא להיות תלויים ב-GitHub Actions. כל הנתיבים כאן חייבים לבנות את **אותו branch / אותו SHA** דרך `bash ci/android_candidate_build.sh`, ולהפיק APK + AAB + SHA256 + SOURCE_COMMIT + log. המאגר נשאר פרטי. אין כרטיס אשראי, אין pay-as-you-go ואין פתיחת repo לציבור.

## סדר ניסיון

### A1 — GitHub Codespaces
- מכסה חינמית נפרדת מ-GitHub Actions בחשבון אישי.
- GitHub Free: 120 core-hours + 15GB-month; GitHub Pro: 180 core-hours + 20GB-month.
- אפשר להתחיל שימוש במכסה הכלולה בלי אמצעי תשלום; אחרי מיצוי המכסה השימוש נחסם אם אין אמצעי תשלום.
- private repository בבעלות חשבון אישי נתמך.
- repo מוכן: `.devcontainer/devcontainer.json` + `.devcontainer/sos_build.sh`.
- deep link ל-candidate: `https://codespaces.new/michaels7482-commits/11/tree/candidate/sos-integrated-2026-09-12?quickstart=1`
- מקור: https://docs.github.com/en/billing/concepts/product-billing/github-codespaces
- מקור: https://docs.github.com/en/codespaces/about-codespaces/what-are-codespaces

### A2 — Floot native build
- Project קיים: `SOS Build Worker` (`c314bbfa-0ccf-4912-ab66-f9cf16120261`).
- נכון לבדיקה האחרונה: 2 native builds חודשיים חינמיים זמינים.
- daily action quota עשוי לחסום זמנית; לבדוק מחדש לאחר reset ולא לשדרג בתשלום.

### A3 — CircleCI Free
- Free: ללא כרטיס; עד 6,000 דקות build על small Docker לפי עמוד התמחור, ו-30,000 credits לשימוש אישי לפי docs.
- private/non-open-source builds נתמכים במכסת Free.
- repo מוכן: `.circleci/config.yml` מריץ את ה-build script הקנוני.
- מקור: https://circleci.com/pricing/
- מקור: https://circleci.com/docs/guides/plans-pricing/credits/

### A4 — Buildkite Free hosted Linux
- Free: ללא כרטיס; עד 2,000 Linux vCPU minutes/month.
- hosted agents תומכים private GitHub אחרי התקנת GitHub App עם read-code על repo ספציפי.
- repo מוכן: `.buildkite/pipeline.yml`.
- מקור: https://buildkite.com/pricing/
- מקור: https://buildkite.com/docs/agent/buildkite-hosted/code-access

### A5 — GitLab Free CI
- Free: $0, ללא כרטיס, 400 compute minutes/month.
- להשתמש כ-build-only private mirror/import; GitHub נשאר Source of Truth.
- repo מוכן: `.gitlab-ci.yml`.
- מקור: https://about.gitlab.com/pricing/

### A6 — Codemagic Individual Free
- 500 free build minutes/month בחשבון אישי על Mac mini M2.
- Android native ו-private GitHub נתמכים דרך GitHub App.
- billing נוסף הוא מסלול נפרד; אין להפעיל billing.
- repo מוכן: `codemagic.yaml`.
- מקור: https://docs.codemagic.io/billing/pricing/
- מקור: https://docs.codemagic.io/yaml-quick-start/building-a-native-android-app/

### B1 — Appcircle Starter
- Starter מוגדר Always Free: 20 builds/month, 30 minutes max/build, Android Java/Kotlin ו-GitHub connection נתמכים.
- לפני שימוש יש לוודא במסך signup שאין דרישת כרטיס; אם יש — לעצור.
- מקור: https://appcircle.io/pricing
- מקור: https://docs.appcircle.io/build/manage-the-connections/connection-guides

### B2 — Semaphore
- $15 free credits/month (בערך 2,000 דקות Ubuntu x64 2-vCPU לפי pricing) ו-private GitHub via GitHub App.
- לפני שימוש יש לוודא שאין דרישת payment method במסלול free; אם יש — לעצור.
- repo מוכן: `.semaphore/semaphore.yml`.
- מקור: https://semaphore.io/pricing
- מקור: https://docs.semaphore.io/using-semaphore/connect-github

### B3 — Buddy Free
- Free: 300 pipeline GB-minutes; docs מציינים No credit card required.
- GitHub ו-Android CI נתמכים, כולל Docker/custom build environment.
- לחבר רק אם A routes לא זמינים; אין צורך לפצל Source of Truth.
- מקור: https://buddy.works/pricing
- מקור: https://buddy.works/docs/basics/workflows/android

## TESTED HOLD / REJECT

### Local ChatGPT container — HOLD (confirmed 12.09.2026)
- Java 21 קיים, אבל Android SDK/Gradle אינם מותקנים.
- DNS/network מתוך shell חסומים (`services.gradle.org` לא נפתר).
- שכבת ההורדה הנפרדת נבדקה מול Gradle ו-Android command-line tools וגם היא לא הצליחה להוריד את קבצי ה-ZIP.
- לכן אין כרגע דרך אמינה להתקין כאן Android SDK/Gradle ולהפיק APK current-head.
- אם סביבת הכלים משתנה בעתיד, יש לבדוק מחדש; אין צורך לחזור על אותה בדיקה בכל ריצה.

### Vercel Hobby — HOLD (confirmed 12.09.2026)
- החשבון המחובר קיים על plan `hobby` וללא פרויקטים.
- החיבור הזמין בצ'אט יודע לנהל/לפרוס פרויקט קיים אבל אינו חושף יצירה/import של פרויקט חדש מתוך ה-private GitHub repo.
- לכן הוא אינו מסלול אוטונומי כרגע. אין לבקש ממיכאל לפתוח פרויקט ידנית רק כדי לעקוף CI כל עוד A-routes קיימים.

### Netlify Free — HOLD (confirmed 12.09.2026)
- החשבון המחובר קיים על Team חינמי.
- אין כרגע project/site של SOS.
- החיבור הזמין בצ'אט יודע ליצור אתר ריק, לנהל site קיים ולפרוס site קיים, אבל אינו חושף חיבור GitHub/import/build-command לפרויקט חדש באופן שמאפשר לקחת את ה-private repo ולבנות ממנו Android אוטונומית.
- לכן אין ליצור למיכאל אתר ריק או להחזיר לו עבודת setup ידנית כל עוד A-routes קיימים.

### Bitrise — HOLD
יש סתירה בין מקורות רשמיים: עמוד pricing מציג Hobby חינמי ללא כרטיס, אבל Getting Started מציין שבנייה דורשת trial/Pro ושה-trial דורש כרטיס. עד הבהרה חדשה לא משתמשים בו.

### Public-repo tricks — REJECT
אסור להפוך את repo לציבורי כדי לקבל CI חינם.

### Paid trials / card verification — REJECT
גם חיוב אימות קטן או trial שלא מחייב בפועל אינו מתאים לכללי הפרויקט אם נדרש כרטיס.

## כלל מעבר בין ספקים
1. sync HEAD טרי של `candidate/sos-integrated-2026-09-12`.
2. provider חייב checkout לאותו SHA.
3. להריץ `bash ci/android_candidate_build.sh` — אין build logic חלופי.
4. PASS דורש `dist/ci/status.txt=result=PASS`, APK+AAB לא ריקים, `SOURCE_COMMIT.txt` = אותו SHA ו-SHA256 לשני הקבצים.
5. AAB ללא חתימת release מאושרת הוא build evidence בלבד, לא קובץ להעלאה ל-Google Play.
6. לאחר APK ראשון אמיתי יש להריץ `SOS_VERIFY_REPRODUCIBLE=1 bash ci/android_candidate_build.sh` במסלול מתאים כדי לבדוק clean-build reproducibility.
7. real-device/SIM acceptance נשאר gate נפרד לפני public release.
