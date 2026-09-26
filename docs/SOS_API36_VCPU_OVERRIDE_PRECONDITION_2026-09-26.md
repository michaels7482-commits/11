# SOS — API36 vCPU OVERRIDE PRECONDITION — 2026-09-26

## Result
APPLY.

The installed Android Emulator on the home Windows host exposes a supported runtime flag:

`-cores <number>  Set number of CPU cores to emulator`

Local `-help-cores` states that the flag requests a virtual CPU core count and is intended for accelerated CPU emulation, mapping virtual cores to host cores.

## Why this matters
The previous A/B changed only `config.ini`, while effective runtime topology still came from `hardware-qemu.ini` and remained four cores. A command-line `-cores` override gives the next experiment a reversible runtime-level control without mutating the AVD hardware file.

## Fresh host checks
- Remote command channel: healthy.
- SOS-owned runner: one `Runner.Listener.exe` observed.
- `adb.exe`: present.
- emulator/QEMU: none active before this preparation.
- Available AVDs:
  - `sos-api35-p5-clean`
  - `sos-api35-p5`
  - `sos-api36-final-ui`
- API36 target AVD: `sos-api36-final-ui`.

## Next bounded diagnostic
When the isolated API36 lane is executed:
1. preserve P6 watcher/autopilot isolation and restore them in the same run;
2. keep WHPX + host GPU; software rendering remains forbidden;
3. cold/no-snapshot boot `sos-api36-final-ui` with a runtime `-cores 3` override;
4. verify runtime logs actually expose CPU0..CPU2 only before interpreting behavior;
5. stop at first concrete error / stable ADB outcome;
6. restore lane and read back zero emulator/QEMU processes;
7. preserve frozen source/APK identity.

No frozen app mutation, rebuild, re-sign, SMS/carrier action, or P5 execution is authorized by this note.
