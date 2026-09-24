# SOS API36 HARDWARE GRAPHICS RECOVERY DECISION — 2026-09-24

## Scope
Post-Frozen/API36 preparation only. Frozen P6 source/APK MUST NOT be rebuilt, re-signed, substituted, or promoted from emulator evidence. P6 physical/carrier remains parked during the S22-only window.

## Verified failure boundary
- WHPX VM acceleration is usable.
- API36 AVD exists.
- Host OpenGL/Vulkan startup failed before ADB visibility.
- Software emulation is forbidden.
- P6 ADB lane was restored after prior attempts.

## Official Android evidence applied
Android Emulator documents `-accel on` as forcing VM/hypervisor acceleration and failing if unavailable. It separately documents `-gpu <mode>` as the graphics renderer selector. Android Emulator release notes document Windows `angle_indirect` as the stable ANGLE D3D renderer variant, and separately identify SwiftShader as a software renderer.

Sources:
- https://developer.android.com/studio/run/emulator-commandline
- https://developer.android.com/studio/releases/emulator

## Decision
**APPLY (next safe Windows runtime window):** test `-accel on -gpu angle_indirect` with the existing API36 AVD, because it preserves mandatory VM hardware acceleration while routing graphics through Windows ANGLE/D3D instead of the failing host OpenGL/Vulkan path.

**REJECT:** `swiftshader_indirect`, `-accel off`, `-no-accel`, or any software CPU/graphics substitution.

## Safety gate before launch
1. Fresh ADB device count must be zero during S22-only mode.
2. Temporarily isolate P6 watcher/autopilot only for the bounded API36 attempt.
3. Re-check `emulator -accel-check`; require success.
4. Launch one API36 AVD only; no second emulator.
5. Require ADB visibility + API 36 + exact intended package identity before runtime visual evidence.
6. If ANGLE fails before ADB, stop the emulator; do not fall back to software rendering.
7. Restore P6 watcher/autopilot and read back state in the same cycle.

## PASS boundary
ANGLE boot is only an API36 execution-path recovery. It does NOT satisfy P6 and does NOT authorize release. Runtime visual evidence still requires real screenshots/state inspection and the Final UI Gate remains subject to Michael's explicit visual approval.
