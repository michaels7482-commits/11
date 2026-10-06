# RAMZOR CORE 016 — Direct SMS consistency defect

Date: 2026-10-06

## Verified contradiction
On branch `ramzor-core-016-sos-consistency`:
- `AppConfig.load()` and `save()` force `oneTapSmsEnabled=false`.
- `QuickHelpActivity.onCreate()` ignores that flag and attempts direct SMS whenever an explicit RED target exists and Android already has SEND_SMS permission.
- `OneTapSetupActivity` still requests SEND_SMS and describes direct sending as active.
- AndroidManifest still declares SEND_SMS.

Therefore a stale permission can keep direct transmission reachable even though the current config policy says it is disabled.

## Required reusable guard
Direct SMS may execute only when ALL are true:
1. exact private RED target exists;
2. explicit current policy flag is true;
3. SEND_SMS permission is granted;
4. telephony messaging exists;
5. default SMS subscription is valid.

If policy is false, the route must open a prepared SMS composer and must never auto-send merely because a stale permission remains granted.

## Regression tests
- policy=false + permission=granted => NO direct send; composer route.
- policy=false + permission=denied => composer route; no permission request from emergency path.
- policy=true + permission=granted + valid SIM => direct-send path may run.
- no exact RED target => no direct send.
- failed/uncertain direct send => never choose another recipient automatically.

## Device gate
Physical S22/SIM verification remains required before promotion. No release/publication is authorized by this receipt.
