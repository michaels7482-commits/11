# SOS — API36 OFFICIAL TEST MATRIX
Date: 2026-09-25
Scope: same frozen APK; hardware acceleration only.

## APPLY — Android 16 behavior checks
Official Android 16 guidance requires explicit attention to:
- edge-to-edge behavior for apps targeting API 36;
- predictive back behavior on Android 16;
- 3-button navigation predictive-back behavior;
- compatibility-framework testing to isolate targeted behavior changes.

Official references:
- https://developer.android.com/about/versions/16/behavior-changes-16
- https://developer.android.com/about/versions/16/behavior-changes-all
- https://developer.android.com/about/versions/16/reference/compat-framework-changes
- https://developer.android.com/guide/app-compatibility/test-debug

## APPLY — runtime matrix
When hardware API36 runtime becomes available, execute on the exact frozen APK:
1. launch / foreground / relaunch;
2. gesture navigation;
3. 3-button navigation;
4. back-to-home and cross-activity predictive back;
5. edge-to-edge clipping/insets review;
6. dark mode;
7. 200% font;
8. traffic-light actions and fallback truth;
9. no crash/ANR;
10. no real SMS;
11. installed base.apk SHA256 rehash;
12. hash-bound screenshots/XML/state.

## APPLY — hardware graphics policy
The Android Emulator supports hardware acceleration paths; SOS policy remains stricter:
- WHPX/host hardware acceleration must be positive;
- no software renderer;
- no SwiftShader;
- no -accel off;
- a failed host-GPU boot is a blocker to solve, not permission to downgrade evidence quality.

Official emulator release notes:
- https://developer.android.com/studio/releases/emulator

## PARK
- Software-rendered API36 evidence.
- Any emulator used while it could contaminate the exactly-one-physical-device P6 lane.
- Runtime visual PASS without ADB-visible hardware runtime and captured evidence.

## Success receipt
API36 may close only when the same frozen APK is installed and rehashed on a hardware-accelerated API36 runtime and all matrix rows above have durable evidence.
