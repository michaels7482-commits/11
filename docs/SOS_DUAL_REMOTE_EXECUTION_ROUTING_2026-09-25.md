# SOS — DUAL REMOTE EXECUTION ROUTING — 2026-09-25

Two authorized Windows Remote lanes are live.

## Canonical home Windows lane
Role: Android/API36/P6 infrastructure.
Verified:
- live Remote command/read
- one SOS Runner.Listener
- ADB process available
- Android SDK + Emulator 37.1.11 + API36 image
- no emulator process when idle

## Laptop lane
Role: independent CONTROL / QA / STATIC / RECOVERY.
Verified:
- live Remote command/read
- no SOS runner
- no ADB
- no Android SDK/emulator

## Rules
- Never duplicate runner/watchdog onto the laptop while the canonical home lane is healthy.
- Never promote the laptop to P6 authority without fresh explicit evidence.
- Use laptop for independent validation, static checks, evidence review and recovery continuity.
- Use home Windows for Android runtime work.
- If either Remote lane drops, continue safe work through the other lane + GitHub.
