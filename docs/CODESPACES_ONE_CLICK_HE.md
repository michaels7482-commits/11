# SOS — Build פרטי ב-Codespaces בלחיצה אחת

זהו מסלול failover ל-Android כאשר GitHub Actions חסום במכסה. הוא שומר את המאגר פרטי ואינו דורש להפוך אותו לציבורי.

## קישור ישיר ל-BUILD TARGET הקפוא הנוכחי

https://codespaces.new/michaels7482-commits/11/tree/build/sos-rc-2026-09-13-e8edab9c662e30dbd98945e33bac0d003f63a02f?quickstart=1

BUILD TARGET:
- branch: `build/sos-rc-2026-09-13-e8edab9c662e30dbd98945e33bac0d003f63a02f`
- exact SHA: `e8edab9c662e30dbd98945e33bac0d003f63a02f`

לפני שימוש עתידי בקישור הזה יש לקרוא מחדש את `docs/SOS_RELEASE_TRUTH_HE.md` ואת `docs/EXECUTION_PRIORITY.md`. אם הם מצביעים ל-RC חדש יותר, ה-RC החדש גובר על הקישור במסמך זה ואין לבנות RC ישן.

## מה קורה אחרי הלחיצה

1. GitHub פותח Codespace ישירות על ה-RC הקפוא exact-SHA, לא על `candidate` נע.
2. `.devcontainer/devcontainer.json` מרים סביבת Android/JDK מה-image ה-immutable המאושר.
3. `postCreateCommand` מפעיל אוטומטית `.devcontainer/sos_build.sh`.
4. Codespaces מגדיר `SOS_REQUIRE_FROZEN_RC=1`; build של moving candidate נכשל לפני Gradle.
5. הסקריפט מאמת checkout נקי ו-exact source ומפעיל רק את `ci/android_candidate_build.sh` הקנוני.
6. `SOS_VERIFY_REPRODUCIBLE=1` נדרש באותה ריצה: build ראשון + build נקי שני חייבים להפיק outputs תואמים לפי חוזה ה-build.
7. ה-build מריץ preflight, lint, APK/AAB, package/version/SDK/permissions, APK signature state, mandatory 16KB zipalign, byte-level unsigned-candidate-AAB proof, SHA-256, build log ו-`SOURCE_COMMIT`.
8. PASS תקף רק אם `REPRODUCIBILITY_PASS=1`, `build.log` קיים ולא-ריק, וכל evidence שייך בדיוק ל-SHA הקפוא.
9. אחרי PASS, publication מותרת רק לענף immutable פר-SHA: `artifacts/sos-codespaces-<FULL_SOURCE_SHA>`. אין force-push ואין branch משותף בין builds.
10. אם ענף artifact לאותו SHA כבר קיים, idempotent PASS מותר רק אם כל evidence וה-artifacts החובה קיימים ולא-ריקים, status/manifest קשורים ל-SHA הנכון, verification JSON ו-SHA256SUMS עקביים עם bytes של ה-APK/AAB, build log מכיל exact source PASS marker, reproducibility הוא PASS וה-APK/AAB המרוחקים זהים byte-for-byte ל-build המקומי המאומת.

אין צורך להקליד פקודת build ידנית.

## חוזה Artifact

Artifact מתקבל רק אם:
- `SOURCE_COMMIT.txt` שווה בדיוק ל-SHA הקפוא.
- `status.txt` מציין PASS.
- APK + AAB קיימים ואינם ריקים.
- `REPRODUCIBILITY_PASS=1`.
- `BUILD_LOG.txt` קיים ולא-ריק ומקורו ב-`$DIST/build.log`; publisher מסרב לפרסם אם הלוג חסר.
- במסלול של artifact branch קיים, גם `ARTIFACT_MANIFEST.txt`, `SHA256SUMS.txt`, badging/signature/metadata/16KB/reproducibility evidence ושני ה-artifacts עצמם חייבים להיות קיימים ולא-ריקים לפני idempotent PASS.
- במסלול branch קיים, תוכן `ARTIFACT_VERIFICATION.json`, `SHA256SUMS.txt` ו-`BUILD_LOG.txt` נבדק מחדש מול bytes של הארטיפקטים ו-exact source SHA; nonempty בלבד אינו מספיק.
- `ARTIFACT_VERIFICATION.json` הוא schemaVersion 3 עם `buildToolsVersion=36.0.0`, `zipalign16k=PASS`, `aabSignatureState=UNSIGNED_VERIFIED`, `playUploadReady=false`.
- SHA-256 ל-APK ול-AAB קיים ותואם לקבצים שפורסמו.
- publisher בוחר רק את שמות ה-output הסופיים הקנוניים לפי SHORT_SHA; FIRST_BUILD לעולם אינו publish source.

## עלות

המסלול מיועד רק למכסה הכלולה/חינמית של GitHub Codespaces. אם GitHub מציג דרישה להוסיף אמצעי תשלום, תקציב overage, paid trial או שדרוג — לא ממשיכים במסלול הזה, לא מוסיפים כרטיס ועוברים לספק ה-failover הבא.

## מה Artifact כזה עדיין אינו מוכיח

APK/AAB של candidate אינם תחליף ל-real-device/SIM acceptance. Candidate AAB הוא `UNSIGNED_TEST` ואינו מועמד Play חתום. Google Play release עובר בנפרד רק דרך `ci/android_signed_release.sh` עם release secrets מוגנים.
