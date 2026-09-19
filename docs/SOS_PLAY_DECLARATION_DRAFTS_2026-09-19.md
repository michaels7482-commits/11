# SOS רמזור — Play Declaration Drafts

עודכן: 2026-09-19

מעמד: DRAFT / submission-readiness בלבד. יש לאמת מול ה-Final Visual RC ומדיניות Google Play העדכנית ביום ההגשה.

## 1. עובדות מאומתות מה-RC הקנוני הנוכחי

RC:
`af6f71cc14e8721022f0e1aa442d11b9b4d52223`

APK SHA-256:
`c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734`

Android:
- compileSdk 36
- targetSdk 36
- Build Tools 36.0.0
- minSdk 26

### SEND_SMS scope — verified in source

Direct/background-like SMS dispatch exists only in the explicit one-tap SOS / RED path:
- Home RED routes to `QuickHelpActivity`.
- `QuickHelpActivity` checks `Manifest.permission.SEND_SMS`.
- only when permission is already granted and a valid default SMS subscription exists, it calls:
  `SmsManager.sendTextMessage(canonicalPhone, ...)`.
- target is the private SOS contact selected/configured by the user beforehand.
- endpoint is canonicalized before dispatch.
- duplicate-send/process-death guard is persisted before dispatch.
- dispatch outcome is journaled before direct send.
- if permission/telephony/subscription/safety prerequisites are unavailable, direct SMS fails closed and the app opens a user-mediated prepared channel instead.

GREEN/YELLOW do NOT use direct `SmsManager`:
- `MainActivity.showSendOptions(...)` states: "שום דבר לא נשלח עד שאתה בוחר WhatsApp, SMS או חיוג."
- SMS uses `Intent.ACTION_SENDTO` + `smsto:`.
- WhatsApp is a prepared handoff.
- calls use a user-mediated dialer.

Current in-app privacy copy also states:
"SEND_SMS מתבקשת רק למסלול SOS הישיר שהמשתמש מפעיל במפורש ובוחר לו יעד פרטי מראש. ללא ההרשאה נשאר מסלול הודעה מוכנה וחיוג ידני."

## 2. Draft — Google Play SEND_SMS Permissions Declaration

### Core functionality

SOS רמזור is a physical/personal safety and emergency-alert application for situations in which a user may be in acute distress and unable to communicate normally.

The restricted SEND_SMS permission is used only for the app's explicit RED / one-tap SOS flow.

The user configures a private trusted SOS contact in advance. When the user deliberately activates the RED emergency action, the app can request a direct SMS dispatch to that preselected private contact so the emergency request does not depend on opening and manually completing a messaging composer during acute distress.

SEND_SMS is not used for marketing, invitations, analytics, account verification, routine messaging, GREEN/YELLOW status messages, contact discovery, or communication with public/official services.

### User initiation

The direct SMS flow is initiated by a deliberate RED SOS action.

The app does not silently select a recipient. The SOS target is selected/configured by the user beforehand.

### Fallback

If SEND_SMS is not granted, telephony messaging is unavailable, no default SMS subscription exists, or the app cannot persist its duplicate-send safety guard/outcome state, the app does not attempt a direct SMS. It falls back to a user-mediated prepared messaging flow.

### Recipient scope

The direct recipient is a private trusted person selected by the user. No public body, peer-support service, emergency service, or partner organization is silently subscribed to receive RED presses.

### Data access boundary

The current baseline does not request:
- READ_SMS
- RECEIVE_SMS
- READ_CONTACTS
- CALL_PHONE
- location
- microphone

Contact selection uses a scoped picker or manual number entry rather than broad contact-book access.

## 3. Draft — reviewer demo script for SEND_SMS

Reviewer video / Play review walkthrough:

1. Launch the app through the normal launcher.
2. Show the Home screen and the three levels: GREEN / YELLOW / RED.
3. Open GREEN:
   - show the text explaining nothing is sent automatically;
   - show WhatsApp/SMS/call options;
   - show that SMS opens a composer via ACTION_SENDTO rather than direct sending.
4. Repeat briefly for YELLOW.
5. Show the setup flow:
   - manually add/select a private trusted contact;
   - assign the contact to RED;
   - select it as the one-tap SOS target.
6. Return to Home and activate RED.
7. Show the direct-SMS permission context and explain that SEND_SMS exists only for this RED emergency action.
8. With permission granted on a real SIM test device:
   - activate RED;
   - show the selected private target;
   - show the app's dispatch state without claiming recipient read/availability.
9. With SEND_SMS denied/revoked:
   - activate RED again;
   - show that direct dispatch is unavailable;
   - show the prepared SMS/WhatsApp fallback;
   - demonstrate that the user still controls the fallback send.
10. Show Privacy/Information screen and the statement that the app is not a replacement for emergency services or professional care.

Evidence to retain:
- exact submitted APK/AAB SHA
- manifest permission inventory
- video used for declaration
- screenshots of permission context
- denied-permission fallback evidence
- current privacy policy
- release version/source SHA

## 4. Draft — Health Apps Declaration preparation

Do not choose final categories until the Final Visual RC copy/features are frozen.

Facts that should remain consistent:
- the app supports a user in distress in contacting trusted people;
- it is not a diagnostic tool;
- it does not diagnose suicide risk, psychiatric conditions, or medical conditions;
- it does not claim to monitor the user's health state;
- it does not replace emergency services or professional care;
- any peer/community resources are separate, externally opened services and are not silently contacted;
- any future paired responder service must describe exactly what is delivered/acknowledged and avoid a guarantee of rescue.

Before submission:
- map the final feature set to the current Health Apps Declaration categories;
- make Store listing, declaration, privacy policy and in-app wording consistent;
- remove any unsupported medical/clinical claim.

## 5. Draft — Privacy / Data Safety boundary for current baseline

Current baseline truth:
- private support circle stored locally;
- personal-data storage protected locally using Android Keystore/AES-GCM per current in-app privacy copy;
- no Android INTERNET permission;
- no analytics SDK;
- no advertising;
- no tracking SDK;
- no broad READ_CONTACTS;
- no READ_SMS/RECEIVE_SMS;
- no background location;
- no microphone.

The Final Visual RC will require a fresh Data Safety/privacy analysis if it adds:
- FCM/push;
- paired responders/backend;
- RED-only location;
- account identity;
- partner organization delivery;
- any remote telemetry.

Never reuse this baseline declaration unchanged after those features are implemented.

## 6. Draft — Location declaration for future Final Visual RC

If RED-only location is implemented:
- location is requested only in direct context of RED emergency action/setup consent;
- location is one-shot / foreground / transactional;
- no background tracking;
- primary RED alert dispatch does not wait for location;
- if location is unavailable/denied, RED continues without it;
- request minimum necessary precision;
- UI truthfully indicates whether a location was actually attached.

This future feature creates a new artifact and requires a fresh permission/Data Safety/Health/Privacy review.

## 7. Draft — Push / responder delivery wording

Forbidden claims unless independently proven:
- "ההודעה נמסרה" based only on server acceptance;
- "האדם ראה";
- "עזרה בדרך";
- "נשלח לכולם" when one channel failed.

State model:
1. REQUEST_CREATED
2. SERVER_ACCEPTED
3. DEVICE_DELIVERY_SIGNAL (only if technically measured)
4. HUMAN_ACK
5. FAILED / UNKNOWN

Human ACK must be a distinct explicit action.

## 8. WhatsApp truth boundary

Current personal WhatsApp flow:
- prepared/opened for the user;
- never describe as automatically sent.

Future WhatsApp Business Platform:
- separate product/backend/economic decision;
- requires business/platform onboarding and current Meta policy/rate review;
- must not be treated as available until actual delivery API evidence exists.

## 9. Submission blockers to resolve later

Before public Play submission:
- identify account type/creation date;
- if applicable, complete 12-testers / 14-day closed-test requirement;
- pay USD 25 one-time full-distribution registration if a full account is not already available;
- create public non-PDF privacy-policy URL;
- complete SEND_SMS declaration;
- complete Health Apps Declaration;
- complete Data Safety;
- complete location declaration if Final Visual RC includes location;
- run security gate and Play pre-launch report.

## Truth rule

This draft must be regenerated/verified against the exact Final Visual RC before submission.
No sentence in a store/declaration form may describe a planned feature as already implemented.
