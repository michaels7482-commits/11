# RAMZOR-CORE-016 — Canonical Action Map

Status: implementation-ready specification on a non-release branch.
Task ID: RAMZOR-CORE-016.
Repository: michaels7482-commits/11.
No publish or release is authorized by this document.

## Product invariant
GREEN = immediate human contact.
YELLOW = personal support circle.
RED = urgent help path.
These are escalation states, not decoration. The app does not diagnose and does not replace professional care or emergency services.

## HOME
Primary controls: GREEN, YELLOW, RED.
Secondary: My people, Settings/Accessibility, Official help.
Never rely on color alone: state requires text + icon + stable position.

## GREEN
1. Preferred private contacts.
2. WhatsApp chat by explicit user action.
3. WhatsApp video by explicit user action where supported.
4. Phone dialer intent.
5. Back home.
No silent outbound message.

## YELLOW
1. Select support circle.
2. WhatsApp chat by explicit user action.
3. SMS composer or approved message flow.
4. Optional location-share intent.
5. Back home.
No background tracking.

## RED
1. Call now by explicit user action.
2. WhatsApp video by explicit user action.
3. Critical SMS to the preconfigured private SOS recipient, only under the existing consent and permission gate.
4. Optional location-share intent.
5. Official emergency/help resources in a distinct area.
6. Back home.
Official bodies are not silently inserted into the private circle and receive no automatic alert.

## SOS contract
Repository privacy rules remain authoritative:
- SEND_SMS only for the preconfigured SOS feature.
- Recipient chosen in advance by the user.
- No READ_SMS or RECEIVE_SMS.
- No automatic official-body recipient.
- Web/PWA must not claim silent-SMS equivalence.
- Release permission gates remain blockers until verified.

## WhatsApp contract
"One tap" means opening the closest supported WhatsApp surface as directly as the platform allows. Do not claim guaranteed automatic sending or guaranteed video-call initiation without tested supported behavior.

Fallback: supported intent/deep link -> chooser/open WhatsApp -> phone/SMS alternative -> visible failure state. Never false-DONE.

## Location contract
Location is optional and user-triggered. Until an approved implementation adds location permission, use an external share/map intent requiring user action or keep the control disabled with an accurate explanation. No silent continuous/background location.

## Accessibility
Mandatory:
- minimum 48dp touch targets; target 56dp+ for primary controls;
- tremor-friendly spacing; no precision gestures;
- text/icon/state cue in addition to color;
- RTL Hebrew first; Arabic/Russian localization-ready;
- scalable text and TalkBack labels;
- distinct vibration patterns only when enabled;
- RED voice prompt only under explicit user/accessibility setting;
- reduced-motion path.

## 3D contract
3D is presentation only. The semantic control layer remains standard accessible Android controls. If 3D rendering fails, GREEN/YELLOW/RED actions remain usable. No urgent action may depend on GPU/animation completion.

## No-response safe baseline
Escalation may involve only contacts/actions preconfigured by the user. Provide countdown/cancel where automation exists. Do not silently contact official bodies. Keep minimal local state. Default disabled until exact behavior is approved and device-tested.

## Verification before DONE_VERIFIED
Software:
- build, lint, tests;
- accessibility scan;
- RTL and large-font test;
- state/action navigation tests;
- privacy/permission regression;
- WhatsApp-absent fallback;
- 3D-renderer-failure fallback.

Physical:
- API 36 real-device test;
- Samsung S22 test;
- real SIM/SMS carrier test;
- vibration/audio test;
- TalkBack/tremor usability;
- actual WhatsApp behavior verification.

No claim of working, one-tap, critical, automatic or DONE beyond observed evidence.

## Implementation order
1. State/action model independent from UI.
2. Accessible 2D semantic controls and tests.
3. Existing private-contact/SOS gates.
4. WhatsApp/location intents with truthful fallbacks.
5. Vibration/voice/accessibility preferences.
6. Replaceable 3D presentation layer.
7. Software gates.
8. S22/SIM physical gates.
9. Release candidate only after gates.

## Acceptance
DONE_VERIFIED requires mapped code/readback evidence, mandatory software gates, explicit physical-gate state, agreement between docs and permissions, and no unapproved external release.
