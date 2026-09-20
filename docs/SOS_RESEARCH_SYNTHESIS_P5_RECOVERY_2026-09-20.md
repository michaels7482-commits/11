# SOS רמזור — Research Synthesis / P5 Recovery 2026-09-20

Purpose: convert historical research + fresh primary-source research into execution changes for the current P5 blocker. This file is controller/research truth only; it does not mutate the frozen product RC/APK.

## Correction of a research mistake

A prior working note incorrectly stated that `sdkmanager` itself is deprecated. That is false.

Current Android documentation says:
- the old **SDK Tools package** is deprecated;
- the current **Android SDK Command-Line Tools** package replaces it;
- the current package still includes and documents `sdkmanager` for listing/installing SDK packages and `avdmanager` for AVD management.

Operational consequence:
- keep `sdkmanager` as the canonical package installer;
- refresh the fallback to the current stable Command-Line Tools package instead of inventing a replacement CLI.

## Arm A — Historical toolchain lessons

Historical Studio Shmidt local bootstrap proved a useful pattern:
- discover Android Studio/JBR in standard Windows locations;
- discover the SDK under LocalAppData/ANDROID_SDK_ROOT;
- self-heal only missing free prerequisites;
- keep the human step to authorization/device approval only.

Applied to SOS without mixing product repos:
- Java is accepted only when version >=17;
- Android Studio JBR is reused when compatible;
- otherwise use a portable Microsoft OpenJDK 17 ZIP with its published SHA256 checksum sidecar;
- no admin install is required for the portable fallback.

## Arm B — Current Android command-line tools

Fresh Android Developers source on 2026-09-20:
- current stable Windows command-line archive:
  commandlinetools-win-15859902_latest.zip
- official SHA-256:
  90ae805d20434428bffcb699c290860f19bb5f66a67e6b330067e3de801fb04a
- scripts should pin a specific package/version for stability.

Applied:
- controller fallback now installs the pinned current package under
  `cmdline-tools/sos-current-15859902`;
- checksum is verified before extraction;
- existing Android SDK license state remains mandatory;
- no automatic `sdkmanager --licenses`.

## Arm C — Java compatibility

Historical local logic was too permissive: any `java.exe` in PATH could be selected.

Fresh Android ecosystem guidance continues to use JDK 17 with current Android tooling.

Applied:
- `Test-Java17Plus` validates `java.specification.version`;
- PATH Java <17 is rejected;
- incompatible Android Studio JBR is rejected;
- portable Microsoft OpenJDK 17 is the final free/no-admin fallback;
- Java provenance is written into sdkmanager evidence.

## Arm D — Resolver correctness

The pinned current tool directory originally used a nonnumeric name and could lose resolver ranking to an older numeric cmdline-tools directory.

Applied:
- `cmdline-tools/latest` remains first;
- the checksum-pinned `sos-current-15859902` path is second and explicit;
- only then does generic versioned discovery run.

## Arm E — Evidence continuity

Three local executions ended pre-emulator with exit 32.
The latest durable branch proved only the pointer was transported, so the exact sdkmanager root cause was still hidden.

Applied before any further retry:
- every local fail writes `P5_FAILURE.txt` with exact reason/exit/controller;
- full PowerShell transcript starts before toolchain work;
- evidence source inventory records every source diagnostic file;
- diagnostics are copied one-by-one with LiteralPath;
- wildcard evidence transport is forbidden by policy.

A policy contradiction was also found and removed:
- the checker simultaneously required the old wildcard copy and forbade it.
- this would have made an otherwise healthy runner fail its own policy gate.

## Arm F — Executor research

Historical research remains useful but must be scoped correctly:
- Floot ARM64/no-KVM was useful for diagnostics/build work but is not a P5 acceptance executor.
- generic Linux x86_64/Docker bootstrap helps build/executor acquisition but is insufficient for Android emulator acceptance without hardware virtualization.
- repeated GitHub hosted/self-hosted runs with runner_id=0/steps=null are infrastructure non-evidence, not product failures.
- old CI provider lists were mainly P4/build failover; they do not automatically solve P5 because P5 requires a genuine accelerated Android emulator and visual/runtime evidence.

Current Windows rule:
- Android Emulator `-accel-check` must prove hardware acceleration.
- Android documentation recommends Windows Hypervisor Platform (WHPX) on Windows.
- no software-emulation acceptance fallback.

## Arm G — Autopilot research

Historical `SOS_AUTOPILOT_INSTALL_ONCE.cmd` proves Task Scheduler can maintain a user-level periodic worker.
Its old P5 implementation is stale and must not be reactivated as an authority.

Reusable idea only:
- install-once user-level worker;
- single-instance lock;
- fresh controller sync;
- durable logs.

Rule:
- any future autopilot must delegate to the current canonical one-click and current P5 receipt contract only.

## Arm H — P6 / release continuation

Historical research is still valid:
- P6 cannot be claimed from an emulator;
- physical Android + active SIM/carrier is mandatory;
- single/dual SIM, no-default subscription, permission allow/deny, success/failure/timeout, WhatsApp variants, reboot/widget must remain in the physical matrix.

Current additional release gate:
- exact same APK Android 16/API36 compatibility after genuine P5, before public release.

## Implemented commits from this synthesis

- `c006a7777b077e64970638b7c4275b21064ed50e`
  current Android Command-Line Tools + portable Java 17 fallback.
- `9abdb8938d6e58bf2857e7ca1ce760171c08e944`
  policy aligned to current Android tools and explicit evidence copy; contradictory wildcard requirement removed.
- `a60fa655468309d4ffe257c54894a776de262149`
  require Java 17+ and prioritize pinned current Android tools.
- `0a5b4d64da5b6177ccc1c5a6faac7c3b5f755c4f`
  regression policy locks Java 17+ and pinned tool priority.

## Current decision

Do not revive old provider loops or old P5 scripts.
Do not rebuild/substitute the APK.
Do not retry exit 32 on the previous controller.

Next admissible Windows execution must first sync the current controller containing:
- current checksum-pinned Android CLI;
- Java 17+ validation;
- portable JDK fallback;
- exact failure transcript/inventory;
- corrected execution-lane policy.

Then:
P5 exact APK -> genuine PASS -> immediate P6 same APK -> API36 same-APK compatibility -> release continuation.
