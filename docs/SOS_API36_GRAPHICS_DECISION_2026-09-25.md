# SOS — API36 GRAPHICS DECISION — 2026-09-25

## APPLY
- Android Emulator 37.1.11 already installed.
- Windows Hypervisor Platform (WHPX) remains the required VM acceleration path.
- `-gpu host` remains the only accepted renderer for SOS API36 runtime evidence on this Windows host.
- Continue diagnosing the current host-GPU boot boundary; do not downgrade evidence quality.

## REJECT
- `angle` / `angle_indirect`: deprecated by current Android Emulator documentation and not accepted under SOS's hardware-only graphics policy.
- `software`, `lavapipe`, `swiftshader`, `swangle`: explicitly software rendering.
- `-accel off`: forbidden.
- Any emulator result as substitute for P6 physical/carrier evidence: forbidden.

## Evidence basis
Official Android Emulator documentation:
- Emulator 37.1.11 is Stable (2026-07-30).
- WHPX is the recommended Windows VM acceleration path.
- Current documented GPU modes distinguish `host` hardware acceleration from software modes.
- Deprecated modes include `angle` and `angle_indirect`.

References:
- https://developer.android.com/studio/releases/emulator
- https://developer.android.com/studio/run/emulator-acceleration
- https://developer.android.com/studio/run/emulator-troubleshooting

## Next
Focus only on the first concrete failure in the `-gpu host` / WHPX boot path. Do not spend cycles on renderer substitutions that violate frozen evidence policy.
