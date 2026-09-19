# SOS רמזור — Play Closed Test Runbook

עודכן: 2026-09-19

מטרה: לא לאבד 14 ימים בגלל הכנה מאוחרת אם יחולו דרישות החשבון האישי החדש של Google Play.

מעמד:
READINESS ONLY. אין לפתוח חשבון, לשלם, להזמין בודקים או להעלות build לפני שהמוצר מספיק בשל ובטרם נדרש בפועל.

## Account evidence state

Search of the currently connected Gmail account found:
- ordinary Google Play purchase receipts / Play Games email;
- no Play Console / Google Play Developer account registration email;
- no Developer Registration receipt;
- no Play developer support/account mail;
- no payments email that establishes a developer-registration payment.

Interpretation:
`NO_CONNECTED_GMAIL_EVIDENCE_OF_EXISTING_PLAY_DEVELOPER_ACCOUNT`

This does NOT prove no developer account exists:
- it may use another Google account;
- historical mail may be deleted;
- registration evidence may have different metadata.

Do not ask Michael to investigate while he is unwell. Recheck only when account setup becomes timing-critical.

## Trigger to start the 14-day clock

Start closed testing only after ALL are true:
1. Final Visual RC exists as a real APK/AAB.
2. fresh P4 has passed for that artifact.
3. no known safety/privacy defect makes tester use inappropriate.
4. onboarding clearly labels beta status and emergency-service boundary.
5. privacy policy URL exists.
6. Play account state is known.
7. if SEND_SMS is enabled in the beta, testers understand that carrier SMS may actually be sent to the configured test contact.
8. test contacts explicitly consent.

Do not start the clock on a mockup, unstable build, or baseline that will immediately be replaced.

## Tester target

Google minimum when applicable:
- >=12 opted-in testers continuously for 14 days.

Operational target:
- recruit 16–18 testers;
- keep >=14 active whenever possible;
- never plan at exactly 12.

Reason:
a tester who opts out / loses eligibility can endanger the continuous-minimum requirement.

## Tester mix

Prefer voluntary Android users across:
- Samsung / Pixel / Xiaomi/Redmi / OnePlus/Motorola when available;
- Android 12–16 strongly represented;
- at least one older supported device near minSdk boundary when practical;
- light/dark mode;
- large text / accessibility user where appropriate;
- single-SIM and dual-SIM if available.

P6 carrier/SIM acceptance is separate. Closed testing does not substitute for the formal P6 evidence chain.

## Safety rule for testers

Never instruct testers to simulate a genuine self-harm crisis.

Testing language:
"בדיקת מוצר / TEST בלבד."

For RED:
- tester uses a consenting private test contact;
- the contact knows the exact test window;
- tester never uses an emergency/public endpoint for product testing;
- no volunteer/partner receives tests unless explicitly enrolled for the test;
- screenshots/logs mask phone numbers.

## Tester onboarding package — prepared content

### Short invitation draft

כותרת:
בדיקת בטא סגורה — רמזור SOS

נוסח:
"רמזור SOS היא אפליקציה שנועדה לאפשר בקשת קשר פשוטה מאנשים שנבחרו מראש כשקשה לדבר. זו גרסת בדיקה, והיא אינה תחליף למד״א, משטרה, מוקד חירום או טיפול מקצועי.

בבדיקה נשתמש רק באנשי קשר פרטיים שמסכימים מראש לקבל הודעות TEST. אם תפעיל/י RED עם SMS ישיר, ייתכן שיישלח SMS אמיתי לפי חבילת הסלולר שלך.

נבקש לבדוק התקנה, הגדרה, GREEN/YELLOW, RED בתנאי בדיקה, נגישות, dark mode, גודל טקסט והתנהגות לאחר הפעלה מחדש.

אין צורך לשתף מידע רפואי או נפשי אישי כדי להשתתף."

### Consent checklist
Tester confirms:
- understands this is a beta;
- uses consenting test contacts;
- understands possible real SMS carrier charge;
- will not use public emergency/peer endpoints for testing;
- may stop participation at any time;
- will report device/model/Android version and product feedback only;
- no need to disclose health diagnosis.

## Day 0

- create closed-test track;
- upload exact Final Visual RC AAB;
- record versionCode/versionName/AAB SHA;
- add tester group;
- send opt-in link;
- verify at least operational target (16–18) invited;
- confirm >=12 have actually opted in;
- capture opt-in evidence without exposing personal info in public repo.

## Days 1–14

Daily management:
- verify tester count remains safely above 12;
- monitor crashes/ANRs;
- collect structured feedback;
- do not push a materially different artifact casually if it would undermine meaningful test evidence;
- classify findings:
  - safety blocker;
  - crash/ANR;
  - RED dispatch defect;
  - permission problem;
  - accessibility;
  - onboarding confusion;
  - visual issue;
  - feature request.

Critical defects:
fix -> fresh release candidate -> document whether testing clock / Play eligibility is affected under current console rules.

## Feedback questions

1. האם הבנת תוך כמה שניות מה עושים ב-GREEN/YELLOW/RED?
2. האם היה ברור מי יקבל כל פעולה?
3. האם היה ברור מתי הודעה רק הוכנה ומתי המכשיר ביקש לשלוח SMS?
4. האם RED הרגיש מהיר מספיק?
5. האם היה רגע שבו חשבת שהאפליקציה הבטיחה שהאדם ראה/ענה למרות שזה לא היה ודאי?
6. האם ההגדרה הראשונית הייתה קצרה וברורה?
7. האם הטקסט קריא ב-Dark/Light?
8. האם משהו נשבר בגודל טקסט גדול?
9. האם לאחר restart נשמרו האנשים וההגדרות?
10. האם נתקלת בהרשאה שלא הבנת למה היא נדרשת?
11. דגם מכשיר + Android version.
12. הערה חופשית.

No question asks for diagnosis, trauma history or mental-health disclosure.

## Evidence retained for Production access

- exact artifact identity;
- tester-count/opt-in continuity evidence;
- test start/end dates;
- device/Android coverage summary;
- feedback themes;
- bugs found and resolved;
- crash/ANR outcome;
- privacy/safety findings;
- explanation of how feedback changed the product;
- final readiness statement.

## Production access draft themes

When Google asks about testing:
- explain real user-facing flows tested;
- explain tester engagement, not just number invited;
- summarize feedback categories;
- describe concrete changes from feedback;
- state safety/privacy boundaries;
- do not claim P5/P6 evidence from Play closed testing unless those formal gates were independently passed.

## Timeline buffer

Nominal minimum:
14 continuous test days.

Planning buffer:
- 2–3 days to recruit/opt-in above minimum;
- 14 continuous days;
- up to ~7 days typical Production-access review per current Google guidance, with possibility of longer review.

Therefore public-release calendar should reserve roughly 3+ weeks from the moment a new Personal account's eligible closed test begins.

## Cost

Tester participation:
- no Google tester fee.
- no assumed tester payment.

Potential user-side:
- carrier SMS/call/data charges based on each tester's plan.

Developer account:
- USD 25 one-time for full/public registration if not already established.

No purchase or registration is authorized by this runbook.

## Stop conditions

Do not start public production application if:
- fewer than the required continuous tester count;
- serious RED safety defect open;
- privacy policy missing;
- declaration mismatch;
- Final Visual RC artifact identity uncertain;
- fresh release gate evidence incomplete.

