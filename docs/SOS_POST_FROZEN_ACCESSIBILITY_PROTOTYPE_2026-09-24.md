# SOS post-frozen accessibility prototype — 2026-09-24

Branch: `ui/post-frozen-accessibility-2026-09-24`

This branch is deliberately separate from the frozen P5/P6 release artifact. It must never be substituted for the accepted APK during P6 carrier acceptance.

## Physical finding being remediated

On the physical Galaxy S22 / Android 16, 200% font scale caused the RED emergency stage to fall below the initial viewport. It remained reachable after one scroll, but that is not sufficient for the Final UI Gate because the highest-priority emergency action must remain immediately reachable.

## Adaptive large-text behavior

When Android font scale is >= 1.7:
- preserve the same Ramzor SOS identity and three-stage hierarchy;
- keep Green, Yellow and Red as the three dominant tactile actions;
- compact non-critical header spacing;
- suppress the decorative SOS beacon;
- use smaller adaptive visual labels while preserving full accessible content descriptions;
- keep full stage detail available to assistive technology;
- preserve large touch targets.

This is adaptive presentation of the same product, not a separate “disabled-person mode”.

## Haptic semantics

The prototype adds distinct traffic-light haptics while respecting the Android system haptic-feedback setting:
- Green: one short pulse;
- Yellow: two separated pulses;
- Red: three stronger separated pulses.

Haptics are reinforcement only. A failure or absence of vibration must never block SOS navigation or dispatch.

## Safety / release boundary

- Frozen source and accepted P5/P6 APK remain unchanged.
- No prototype APK is installed over the physical P6 test app before durable P6 carrier PASS.
- No real SMS is sent by accessibility testing.
- Final UI Gate must re-check 200% font, dark mode, TalkBack semantics, color-independent meaning, target sizes, no-haptics fallback, and visible Red emergency access.

## Static compile proof

`HomeActivity.java` from this branch was compiled with JDK 17 against Android API 36 using minimal dependency stubs solely for syntax/API verification. Result: PASS.
