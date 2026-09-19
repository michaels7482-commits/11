# Final Visual RC — Privacy / Play delta for RED Push + Location

Updated: 2026-09-19

## Scope

This document applies to the planned Final Visual RC only. It does not mutate or describe the current immutable P4/P5 APK.

Planned additions:
- paired trusted-responder Push alerts;
- FCM registration / Internet connectivity;
- notification permission on Android 13+;
- optional RED-only foreground one-shot location;
- coordinates/map-link sharing to preauthorized trusted responders.

## Current release boundary

The current canonical P4/P5 APK remains unchanged and must continue through the baseline P5/P6 chain exactly as published.

The Final Visual RC will be a new artifact and must re-run:
P4 -> P5 -> P6.

## Google Play / Health

All Play developers must complete the Health apps declaration form. Because SOS includes mental/behavioral-health support functionality, the declaration must accurately reflect the live Final Visual RC.

Health-related public claims must remain bounded:
- no diagnosis;
- no clinical risk score;
- no guaranteed rescue;
- no claim that the app "prevents suicide" as a guaranteed medical outcome;
- product intent may state that SOS helps a person request urgent human support when speaking is difficult.

A public, active, non-geofenced privacy-policy URL is required for health-related apps. Do not rely on a PDF-only privacy policy.

## Location

RED location design:
- user opt-in during calm setup;
- foreground only;
- one-shot / short-lived request;
- no ACCESS_BACKGROUND_LOCATION;
- primary SOS never waits for GPS;
- approximate location remains acceptable;
- precise location only when justified and disclosed;
- if unavailable, RED still dispatches without location.

The Final Visual RC must update:
- AndroidManifest permissions;
- in-app disclosure;
- Privacy Policy;
- Data Safety;
- Play location disclosures;
- screenshots/review instructions if needed.

For future Android/Play versions, prefer the narrowest platform-supported one-time precise-location mechanism (including the Android 17 Location Button where applicable).

## Push / Notifications

Planned receiver behavior:
- FCM high-priority data/notification path for paired responders;
- HIGH notification channel;
- sound + vibration if the responder enabled them;
- lock-screen / heads-up where Android allows;
- POST_NOTIFICATIONS on Android 13+;
- device/backend ACK may be shown only as delivery-state evidence;
- no claim that a human read/accepted unless the responder explicitly taps an acknowledgement action.

Full-screen intent is not default and must not be used to impersonate alarm/calling behavior.

## Data minimization

Minimum RED payload:
- opaque event ID;
- sender display name/alias;
- short preconfigured distress message;
- event timestamp;
- callback action;
- optional one-shot location/map link.

Do not include by default:
- diagnoses;
- medical records;
- contact-book contents;
- unrelated usage history;
- background location history.

## Data Safety fields to re-evaluate for Final Visual RC

At minimum review:
- Approximate location;
- Precise location;
- Personal info / identifiers used for pairing;
- App activity only if retained;
- Device or other IDs / FCM token treatment;
- whether data is collected, shared, ephemeral or deleted;
- encryption in transit;
- deletion / retention mechanisms.

Do not copy declarations from the current APK after permissions/features change.

## Permission declaration / review evidence

SEND_SMS remains separately restricted and must continue to match its physical-safety/emergency-alert core use case.

Before Play submission prepare:
1. live permission inventory from the Final Visual RC;
2. current Permissions Declaration;
3. Health Apps Declaration;
4. Data Safety form;
5. public Privacy Policy;
6. Play reviewer instructions;
7. reviewer demo video showing the exact permission-dependent core flows;
8. confirmation that Store Listing claims match runtime behavior.

## Economic boundary

FCM itself is no-cost, but backend infrastructure, Firestore usage, Cloud Functions/Run, WhatsApp Business and partner operations may incur cost or require billing.

No billing activation, card, PAYG or paid plan may be enabled without explicit economic review and Michael's approval.

## Release gate

Final Visual RC cannot be declared Play-ready until:
- runtime permissions match declarations;
- Privacy/Data Safety/Health declarations match the shipped artifact;
- one-shot RED location is proven without background tracking;
- Push failure degrades safely to other preauthorized channels;
- same-artifact P4/P5/P6 passes again.
