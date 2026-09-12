# Performance / package baseline — לא מחכים לקצה

עודכן: 12.09.2026

המדידה נעשתה על ה־APK הירוק האחרון שנשמר מ־commit `51c0813ab24312f9cdea81991e8e8586f96d4aa5`.

## Baseline מאומת

- SHA-256: `42cda7ba96b142433049d141867d695338956475ea628e48898237c1433354af`
- APK size: `58,237` bytes.
- Native `.so` libraries: `0`.
- DEX files: `2`.
- DEX uncompressed total: `100,180` bytes.
- DEX compressed total: `44,444` bytes.

## משמעות

- אין Native payload ולכן גרסת הבסיס אינה דורשת ELF alignment review ל־16 KB page size.
- ה־DEX קטן בכמה סדרי גודל מסף 10 MB שלפיו Google Play הודיעה על אכיפת optimization עתידית לאפליקציות החל מפברואר 2027.
- כל Release עתידי צריך למדוד שוב את אותם נתונים. אם תופיע ספריית `.so`, ה־pipeline נכשל ודורש בדיקת 16 KB מפורשת. אם DEX יעבור 10 MB כאשר R8/minification אינו מופעל, ה־pipeline נכשל ודורש optimization review.

## מה baseline זה לא מוכיח

הוא אינו מחליף מדידת זיכרון בזמן ריצה, ANR/crash vitals או בדיקת מכשיר אמיתי. מדידות runtime יבוצעו בשלב Release Candidate על אמולטורים ומכשירים אמיתיים.
