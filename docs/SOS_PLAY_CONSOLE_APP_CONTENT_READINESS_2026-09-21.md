# רמזור SOS — Google Play App Content Readiness

עודכן: 2026-09-21  
מעמד: PRE-SUBMISSION / NO PRODUCT MUTATION  
מקור אמת הנדסי: repo + Issue #11. מסמך זה אינו PASS ואינו מחליף Play Console evidence.

## עובדות מוצר שכבר ניתנות להצהרה

- שם האפליקציה: **לא מחכים לקצה**.
- אין חשבון משתמש ואין login.
- אין פרסומות ואין SDK פרסומי.
- אין analytics.
- אין Android INTERNET permission.
- אין READ_CONTACTS; בחירת איש קשר נעשית נקודתית או ידנית.
- אין READ_SMS / RECEIVE_SMS.
- אין מיקום, מיקרופון או CALL_PHONE.
- SEND_SMS משמש רק למסלול SOS בלחיצה אחת ליעד פרטי שנבחר מראש.
- האפליקציה אינה שירות חירום רפואי, אינה מאבחנת ואינה מבטיחה מסירה/קריאה/הגעה של עזרה.

## App Content — מה מוכן ומה עדיין חיצוני

### Privacy policy
Prepared:
- `docs/PRIVACY_HE.md`
- `web/privacy.html`
- consistency gate: `tools/check_play_policy_package.py`

Still required before submission:
- public HTTPS URL, non-PDF, non-editable, non-geofenced;
- privacy point of contact / inquiry mechanism;
- link/visibility in Play listing;
- verify privacy policy is accessible from within the submitted app or that the in-app privacy text satisfies the current policy requirement.

### Ads declaration
Product evidence supports the intended answer **No ads**.
Planned Play answer: **NO_ADS**.
Play Console declaration still must be completed and captured as external evidence.

### App access
There is no account or restricted login.
Planned Play answer: **NO_SPECIAL_ACCESS**.
Reviewer instructions are already prepared in `docs/GOOGLE_PLAY_SMS_DECLARATION_HE.md`.
Play Console App access declaration still must be completed and captured.

### Target audience and content
Resolved product-distribution plan for v1: **Ages 18 and over only**.

Rationale:
- the current v1 was not designed, usability-tested or policy-reviewed for minors;
- it contains private emergency-support/SMS behavior and mental/behavioral-health support context;
- Google states that child age groups should be selected only when the app was actually designed and made appropriate for those groups;
- selecting any child age group would add Families-policy and child-data obligations that are outside the frozen v1 release scope.

Planned Play answer:
- Target age group: **18 and over only**.
- Do not select 5 and under / 6–8 / 9–12 / 13–15 / 16–17 for v1.
- Plan to enable **Restrict Minor Access** for v1 when presented by Play Console for an 18+ only target.
- This target-audience decision is separate from IARC content rating; an app can have a lower content rating while still targeting adults only.

A future release that intentionally supports minors requires an explicit new product/privacy/policy decision and a new RC/gate cycle; do not silently broaden the v1 audience.

### Permissions Declaration
SEND_SMS is a restricted permission.
Prepared declaration basis:
- physical safety / emergency alert core functionality;
- exact private RED target;
- one-press direct SMS;
- same-recipient fail-safe;
- WhatsApp remains user-mediated;
- no READ_SMS/RECEIVE_SMS/READ_CONTACTS/Call Log permissions.

Prepared source:
- `docs/GOOGLE_PLAY_SMS_DECLARATION_HE.md`

Submission + approval remain external gates.

### Content rating / IARC
Every Play app must receive a content rating.
Questionnaire must be completed accurately for the submitted product.
No "Unrated" release is admissible.

### Health apps declaration
Every app published on Google Play must complete the Health apps declaration.

Current conservative declaration recommendation:
- **Mental and Behavioral Health** — Google explicitly includes tools for mental health support in this category.
- Do **not** select Medical Device Apps: the current product does not diagnose, treat, calculate clinical risk, prescribe, or interface with medical-device hardware.
- Do not add Emergency and First Aid merely because the product has an SOS path; Google's category is framed around emergency preparedness, first-aid instructions and disaster-response information, which is not the current core function.

This is a policy-preparation recommendation, not evidence that the Play form has been submitted or accepted. The exact form presented by Play Console must still be reviewed at submission time.

### Data Safety
Prepared:
- `docs/GOOGLE_PLAY_DATA_SAFETY_HE.md`

Current conservative model:
- direct SMS may count as off-device collection under Play's definition;
- user-initiated same-recipient transfer may qualify for the sharing exclusion;
- Contacts are not collected by the developer when kept on-device;
- final answers must match the exact form presented on submission date.

### Developer / Play Console requirements
Before release, verify all developer-account / app-registration requirements that are active for the account at submission time.

**Resolved v1 account-type requirement:** because the truthful Health Apps declaration for this product is **Mental and Behavioral Health**, treat v1 as a Health app for Play policy. Google states that developers providing Health apps should use / must register as an **Organization** account, and an Organization account requires a **D-U-N-S number** for identity verification.

Release plan:
- required developer account type: **Organization**;
- D-U-N-S verification: **required**;
- do not change or weaken the Health declaration merely to fit a Personal account;
- current connected Gmail search found no reliable Play Console account-type / account-creation / D-U-N-S evidence, so actual account compliance remains an external evidence gate;
- once Organization compliance is proven, the special 12-testers/14-days rule for new **Personal** developer accounts is expected to be **NOT_APPLICABLE** to the release account; do not mark it so until Organization evidence is captured.

Current policy note:
- effective **30 September 2026**, Play package names must be registered to a verified developer under Android developer verification requirements;
- Google states most Play apps are auto-registered, but registration status must still be checked in Play Console;
- developer account contact/identity information must remain verified and current;
- release readiness requires explicit Play Console evidence of Organization account status, verified D-U-N-S identity, and package/developer verification rather than assuming compliance from repository ownership.

### New personal-account testing requirement
Google currently requires personal developer accounts created **after 13 November 2023** to run a closed test with at least **12 testers continuously opted in for 14 days** before applying for production access.

Applicability depends on the actual Play developer account history/type.
Before production release, classify one of:
- NOT_APPLICABLE, with account-age/type evidence; or
- COMPLETED, with closed-testing + production-access evidence.

Current project evidence does not prove the Play developer account creation date/type. Do not infer eligibility from GitHub, Gmail noise, or repository history.

## Canonical pre-submission order

1. Genuine P5 PASS on exact promoted APK.
2. P6 physical/SIM same APK + carrier/recipient confirmation.
3. API36 same-APK compatibility PASS.
4. Final public privacy URL + privacy contact mechanism.
5. Apply the resolved v1 target audience: Ages 18 and over only + Restrict Minor Access.
6. Resolve Health apps declaration.
7. Complete Ads + App access + Content rating + Data Safety.
8. Produce signed release artifact with semantic equivalence evidence.
9. Complete SEND_SMS Permissions Declaration and Play App Signing evidence.
10. Run `tools/check_public_release_readiness.py`.
11. Submission is allowed only on PASS.

## Official policy references re-verified 2026-09-21

- https://support.google.com/googleplay/android-developer/answer/9859455
- https://support.google.com/googleplay/android-developer/answer/9867159
- https://support.google.com/googleplay/android-developer/answer/9898843
- https://support.google.com/googleplay/android-developer/answer/14738291
- https://support.google.com/googleplay/android-developer/answer/10208820
- https://support.google.com/googleplay/android-developer/answer/10787469
- https://support.google.com/googleplay/android-developer/answer/10144311
- https://support.google.com/googleplay/android-developer/answer/10788890
- https://developer.android.com/google/play/requirements/target-sdk

## Gate truth

This document prepares submission. It does not claim:
- P5 PASS;
- P6 PASS;
- API36 PASS;
- SEND_SMS approval;
- IARC rating;
- Health declaration completion;
- production eligibility;
- public release readiness.
