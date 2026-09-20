# רמזור SOS — Push + Location Future RC Architecture

Status: FUTURE RC / NON-PRODUCT
Updated: 2026-09-20
Current frozen APK is NOT changed by this document.

## 1. Boundary
Push and location are a future product arm only.
They must not be merged into the current P4/P5/P6 candidate.
Any implementation creates a new product APK and therefore restarts P4 -> P5 -> P6.

## 2. Non-negotiable product rule
The current local-first SOS path must remain usable if the user denies:
- notifications;
- approximate location;
- precise location;
- any future network-based feature.

Push/location may add help. They must never become a prerequisite for RED, GREEN or YELLOW.

## 3. Push architecture

### Platform facts
Android 13/API 33+ uses the runtime permission `POST_NOTIFICATIONS` for non-exempt notifications.
Firebase Cloud Messaging on Android commonly uses `FirebaseMessagingService` for foreground/data handling; background notification payloads can be delivered by the system tray.

### Proposed SOS rule
- Push is supplementary, not the sole emergency path.
- Do not represent Push delivery as guaranteed.
- Do not block local SMS/WhatsApp/dialer flows when Push is unavailable or denied.
- Ask for notification permission only in context, after explaining the feature.
- Notification denial must produce a truthful "Push off" state, not an error state.

### Privacy
Default notification text should avoid sensitive mental-health/location content on the lock screen.
Preferred generic content:
- "אדם מהמעגל שלך ביקש קשר"
Detailed content is opened inside the app after the user taps.

No analytics requirement is accepted merely for delivery reporting.
If FCM delivery reporting would require enabling analytics, that reporting remains optional and separate from core product acceptance.

## 4. Location architecture

### Platform facts
For one-time or time-bounded sharing while the feature is in use, Android uses foreground location access.
Android supports approximate and precise location.
On Android 12+, users may grant approximate location even when precise is requested.
Background location requires `ACCESS_BACKGROUND_LOCATION` on Android 10+ and is subject to additional policy restrictions.

### Proposed SOS rule
- NO background tracking.
- NO continuous location collection.
- NO location request at app startup.
- Location is requested only after an explicit user action such as "שתף מיקום".
- Core SOS continues when location is denied/unavailable.

### Permission minimization
Phase 1:
- request `ACCESS_COARSE_LOCATION` only for "שתף מיקום משוער".
- provide the SOS message without location when denied.

Optional Phase 2:
- offer "מיקום מדויק" only if the user explicitly chooses it;
- on Android 12+ request FINE together with COARSE as required by the platform behavior;
- never silently upgrade approximate -> precise.

`ACCESS_BACKGROUND_LOCATION` is forbidden unless a future, separately approved core feature proves it is indispensable. Current product intent does not require it.

## 5. Interaction proposal
In GREEN/YELLOW manual action screen:
- optional button: "📍 צרף מיקום"
- tap -> explanation -> foreground permission only when needed -> preview -> explicit attach/remove.
- message can always be sent without location.

In RED one-tap:
- default future design must NOT pause emergency dispatch waiting for a new location permission dialog.
- location can only be attached automatically if a separate calm-time setup and acceptance contract is later approved.
- until then, RED retains current deterministic target/message behavior.

## 6. Failure states required in future acceptance
Push:
- POST_NOTIFICATIONS allowed.
- POST_NOTIFICATIONS denied.
- token unavailable.
- network unavailable.
- FCM callback delayed/unavailable.
- notification tap returns to safe app state.

Location:
- coarse allowed.
- precise allowed.
- approximate returned after precise request.
- denied.
- location services disabled/unavailable.
- timeout.
- no location fix.
- app continues without location.

## 7. Required future security/privacy gates
- no sensitive lock-screen content by default;
- no device/location identifiers in logs;
- no analytics SDK unless separately approved;
- backend threat model before any Push identity mapping;
- encrypted transport and minimum server retention if a backend exists;
- explicit data deletion path;
- permission audit updated for INTERNET / POST_NOTIFICATIONS / COARSE / FINE;
- background location forbidden by contract;
- Push/location cannot change or replace the private selected SOS target.

## 8. Release rule
Before implementation:
1. Michael approves the Final Visual RC.
2. Push/location design is shown separately with exact data flow and permissions.
3. Privacy threat model is approved.
4. Only then may product code change.

After implementation:
new APK -> P4 -> P5 -> P6.
No evidence from the current frozen APK may be reused as PASS for the new binary.

## 9. Primary platform references checked 2026-09-20
- Android Developers — Request location permissions
  https://developer.android.com/develop/sensors-and-location/location/permissions
- Android Developers — Request location access at runtime
  https://developer.android.com/develop/sensors-and-location/location/permissions/runtime
- Android Developers — Request background location
  https://developer.android.com/develop/sensors-and-location/location/permissions/background
- Android Developers — Notification runtime permission
  https://developer.android.com/develop/ui/compose/notifications/notification-permission
- Firebase — Receive messages in Android apps
  https://firebase.google.com/docs/cloud-messaging/android/receive-messages
- Firebase — Get started with FCM on Android
  https://firebase.google.com/docs/cloud-messaging/android/get-started
