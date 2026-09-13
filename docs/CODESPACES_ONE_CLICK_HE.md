# SOS — Build פרטי ב-Codespaces בלחיצה אחת

זהו מסלול failover ל-Android כאשר GitHub Actions חסום במכסה. הוא שומר את המאגר פרטי ואינו דורש להפוך אותו לציבורי.

## קישור ישיר לענף הקנוני

https://codespaces.new/michaels7482-commits/11/tree/candidate/sos-integrated-2026-09-12?quickstart=1

## מה קורה אחרי הלחיצה

1. GitHub פותח Codespace ישירות על `candidate/sos-integrated-2026-09-12`.
2. `.devcontainer/devcontainer.json` מרים סביבת Android 36 / JDK 17.
3. `postCreateCommand` מפעיל אוטומטית `.devcontainer/sos_build.sh`.
4. הסקריפט הדק מפעיל **רק** את `ci/android_candidate_build.sh` הקנוני.
5. אותו build מריץ preflight, lint, APK/AAB, package/version/SDK/permissions, APK signature, 16KB zipalign, SHA-256 ו-SOURCE_COMMIT.
6. בסיום נוצר בשורש ה-Codespace קובץ יחיד בשם `SOS_ANDROID_BUILD_<12-char-SHA>.zip` עם ה-artifacts והראיות.

אין צורך להקליד פקודת build ידנית.

## כלל exact-SHA

Codespaces הוא worker בלבד. הוא **אינו commit ואינו push** של artifacts חזרה לענף. ה-ZIP נוצר מקומית בסביבה, וה-`SOURCE_COMMIT.txt` שבתוכו חייב להיות ה-HEAD שממנו נבנה.

## עלות

המסלול מיועד רק למכסה הכלולה/חינמית של GitHub Codespaces. אם GitHub מציג דרישה להוסיף אמצעי תשלום, תקציב overage או שדרוג — לא ממשיכים במסלול הזה ולא מוסיפים כרטיס.

## מה ה-ZIP אינו מוכיח

APK/AAB של candidate אינם תחליף ל-real-device/SIM acceptance. AAB של candidate אינו מועמד Play חתום; Google Play release עובר בנפרד דרך `ci/android_signed_release.sh` עם upload key מוגן.
