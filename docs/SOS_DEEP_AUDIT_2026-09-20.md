# רמזור SOS — Deep Audit 2026-09-20

Status: research/QC checkpoint only. This document does not mutate the frozen RC or APK.

## Executive conclusion

The project is directionally strong: exact-APK provenance, fail-closed RED routing, private exact target, SEND_SMS minimization, local encrypted storage, backup disabled, no INTERNET/location/microphone/broad-contacts permissions, emulator-vs-physical gate separation, and evidence-bound P5 are all sound choices.

The audit also found material gaps that must be treated explicitly before public release. The most important are Android-16 runtime compatibility, QuickHelp configuration-change handling, full P6 telephony matrix, Play declarations/privacy publication, and release signing/distribution verification.

## Evidence baseline

Frozen source: af6f71cc14e8721022f0e1aa442d11b9b4d52223
Frozen APK SHA-256: c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734
P4: closed/pass according to canonical project evidence.
P5: open.
P6: locked until genuine P5 pass on the same APK.

## Findings

### A — Keep: exact target + fail-closed SMS behavior

Current QuickHelpActivity:
- canonicalizes one exact preselected RED target;
- never silently substitutes a recipient;
- persists duplicate-send guard before direct SMS;
- uses an explicit immutable PendingIntent;
- requires a valid default SMS subscription;
- falls back if no default subscription exists;
- does not claim delivery/read status from the sent callback.

This is safer than the older research suggestion to silently choose the first active SIM. DO NOT implement that old suggestion. Android's current SmsManager documentation explicitly says a default manager can have INVALID_SUBSCRIPTION_ID on multi-SIM devices with no default. Selecting a subscription silently would also introduce extra telephony-data/permission complexity and reduce user control.

Official references:
- https://developer.android.com/reference/android/telephony/SmsManager
- https://developer.android.com/reference/android/telephony/SubscriptionManager

### B — Critical compatibility gap: targetSdk 36 but P5 runtime is API 35 only

The app targets API 36. Android 16 introduces target-36 behavior changes, including predictive back. Current P5 contract hard-requires SDK 35 only.

Action:
- preserve the existing API35 P5 evidence contract;
- add a separate same-APK API36 compatibility acceptance gate before public release;
- it must not rebuild or substitute the APK;
- verify launcher/home/RED/fallback/widget/back navigation, no crash/ANR, edge-to-edge/insets, dark mode and 200% font on API36.

Official:
- https://developer.android.com/about/versions/16/behavior-changes-16
- https://developer.android.com/develop/ui/views/layout/edge-to-edge

### C — High: QuickHelpActivity claims uiMode/fontScale configChanges without an explicit handler

Manifest currently declares QuickHelpActivity handles:
orientation|screenSize|smallestScreenSize|keyboardHidden|uiMode|fontScale|density|locale|layoutDirection

No app-level onConfigurationChanged implementation was found in QuickHelpActivity. Android documentation warns that opting out of Activity recreation transfers responsibility to the Activity, and for Views it is generally discouraged unless the app explicitly handles the changes.

Risk:
- changing dark theme/font/display/locale while QuickHelp is alive may leave stale resources or layout state;
- current P5 changes dark/font state before launching, so it does not prove live transition behavior.

Action for the next product RC:
- either remove unnecessary configChanges so Android recreates safely, while preserving duplicate-send state correctly;
- or implement explicit onConfigurationChanged handling and test it.
- add regression for live dark/font/display-size changes during QuickHelp, including while dispatch outcome is pending.

Official:
- https://developer.android.com/guide/topics/resources/runtime-changes
- https://developer.android.com/topic/architecture/views/resources/runtime-changes-views

### D — Edge-to-edge: implementation exists, runtime proof still matters

SafeAreaApplication applies systemBars + displayCutout insets to HomeActivity and MainActivity on API35+.
This is a positive implementation and directly addresses enforced edge-to-edge.

Still require runtime visual proof on API35 and API36 that:
- RED/green/yellow controls are not under status/navigation bars;
- dialogs/setup/fallback surfaces remain usable;
- gesture and 3-button navigation both work.

Official:
- https://developer.android.com/develop/ui/views/layout/edge-to-edge

### E — Accessibility: strong direction, expand the acceptance matrix

Current positives:
- RTL;
- very large traffic-light rows;
- semantic contentDescription on primary rows;
- static decorative beacon removed from TalkBack focus;
- no flashing;
- dark theme;
- current P5 now binds observed 200% font + dark state.

Required release acceptance:
- 48dp minimum target for every interactive control, not only primary traffic rows;
- contrast: 4.5:1 normal text, 3:1 large text/graphics;
- TalkBack traversal and spoken labels for all 25 visual states;
- 200% font without clipping/overlap/lost action;
- live font/theme transition on QuickHelp after configChanges decision;
- error/status messages available to accessibility services, not Toast-only where the user must act.

Official:
- https://developer.android.com/guide/topics/ui/accessibility/apps
- https://developer.android.com/develop/adaptive-apps/quality-guidelines/core-app-quality
- https://developer.android.com/about/versions/14/features

### F — Google Play SEND_SMS: current core-use theory remains valid, approval is not automatic

Current Play policy still lists “Physical safety/emergency alerts to send SMS” as an eligible SEND_SMS exception, subject to Play review/approval.

Current product design aligns well:
- SEND_SMS is core safety functionality;
- no READ_SMS/RECEIVE_SMS;
- explicit calm-time target selection;
- prominent explanation before permission;
- safe fallback when denied;
- no silent recipient substitution.

Release gate:
- Permissions Declaration Form;
- reviewer instructions;
- demo video matching the exact submitted AAB;
- Store Listing must prominently describe the core one-press SMS safety function;
- re-check policy on submission day.

Official:
- https://support.google.com/googleplay/android-developer/answer/10208820
- https://support.google.com/googleplay/android-developer/answer/9214102

### G — Contacts: current picker approach is correct and future-friendly

No READ_CONTACTS permission is present. The app uses a scoped system contact picker or manual entry.
Google's 2026 policy explicitly pushes apps that do not need broad contact access toward the Android Contact Picker.

Keep this architecture. Do not add READ_CONTACTS merely for convenience.

Official:
- https://support.google.com/googleplay/android-developer/answer/16926792
- https://support.google.com/googleplay/android-developer/answer/16935362

### H — Privacy/Data Safety: mostly strong, but final declaration must account for off-device SMS and on-device app handoff

Current positives:
- no account;
- no analytics/ads/tracking SDK;
- no INTERNET permission;
- local Keystore/AES-GCM private-circle storage;
- allowBackup=false plus explicit backup exclusions;
- no location/microphone;
- secure reset path.

Google defines “collection” as transmitting data off-device. Direct SMS does transmit message content off-device even though there is no product backend. Google also defines on-device transfer to another app as sharing, but provides a user-initiated-action exception for sharing when the user reasonably expects it.

Action:
- keep the conservative Data Safety draft;
- on submission day map exact Play form wording to direct SMS and WhatsApp/SMS-composer handoff;
- do not claim end-to-end encryption for carrier SMS;
- public privacy policy must be active, non-PDF, non-geofenced, linked in Play and accessible in-app.

Official:
- https://support.google.com/googleplay/android-developer/answer/10787469
- https://support.google.com/googleplay/android-developer/answer/10144311

### I — Location: keep OUT of current RC

Current direct SOS path deliberately has no location permission/data. Keep it that way for this release train.

If location is added later:
- treat as a new product/security/privacy RC;
- prefer minimum-scope user-driven location mechanisms;
- separately approve message-length impact, consent, failure semantics, stale-location semantics, and Data Safety;
- rerun P4 -> P5 -> API36 compatibility -> P6.

Google's April 2026 policy update recommends minimum-scope location access and a location button approach.

### J — SMS payload: current single-segment gate is the right conservative default

The repository already gates the fixed Hebrew one-tap message to <=70 UTF-16 code units and refuses unreviewed multipart/location expansion.

Keep single-segment as the release baseline.
Do not add location/custom emergency prose to direct one-tap until multipart behavior is explicitly designed and physically tested.

### K — P6 physical/SIM matrix must be expanded and made explicit

Minimum physical matrix:
1. single SIM + default SMS;
2. dual SIM + explicit default;
3. dual SIM + “ask every time” / INVALID default;
4. no SIM;
5. radio off / airplane mode;
6. no service;
7. permission granted at setup then revoked before RED;
8. callback success;
9. explicit failure result;
10. delayed/no callback -> uncertain timeout;
11. process death/recreation before and after dispatch request;
12. reboot + widget;
13. WhatsApp installed;
14. WhatsApp Business only;
15. WhatsApp absent;
16. SMS composer present/absent;
17. Samsung physical device;
18. second independent Android OEM/device;
19. gesture navigation;
20. 3-button navigation.

No P6 PASS from emulator.

### L — Release signing/distribution

Current debug/device-test history is not public-release evidence.
Before public release:
- produce signed release AAB/APK through protected secrets;
- use Play App Signing and a separate upload key;
- never commit keystore/passwords;
- verify the Play-generated artifact/package/signing identity before promotion;
- consider code transparency as defense-in-depth, not as a replacement for APK signatures.

Official:
- https://developer.android.com/studio/publish/app-signing
- https://developer.android.com/guide/app-bundle/faq

## Priority decision

P0 — keep current frozen APK unchanged while P5 is open.
P0 — obtain genuine P5 evidence.
P0 — add same-APK Android 16/API36 compatibility acceptance before public release.
P0 — P6 physical/SIM expanded matrix on same APK.
P1 — fix/resolve QuickHelp configChanges behavior in the next product RC and rerun the full chain.
P1 — complete final 25-state visual/TalkBack/200%/dark approval.
P1 — finalize Play SMS declaration, Data Safety, public privacy URL and signing evidence.
P2 — location/push remain separate future RCs only after explicit product/privacy approval.

## Final audit verdict

The project is not “wrong”; its core safety architecture is unusually disciplined. But the correct engineering posture is not to declare the whole system done yet. The current release train still needs genuine runtime P5, Android-16 target-36 runtime acceptance, expanded physical telephony P6, and final policy/signing/privacy evidence before public release.
