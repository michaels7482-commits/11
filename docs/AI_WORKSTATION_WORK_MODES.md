# SHMIDT AI ONE — Ramzor SOS Work Modes

Date: 2026-09-19

This file defines project-specific work modes for the optional SHMIDT AI ONE operator layer. It does not change Android runtime, P4/P5/P6 truth, release state, permissions, exact-SHA requirements, or physical-device boundaries.

## Mode: SOS-READONLY
Default for AI-assisted inspection.

Allowed:
- read repository/docs;
- inspect exact-SHA evidence;
- compare requirements to current implementation;
- prepare test plans;
- identify the next executable delta.

No file mutation.

## Mode: SOS-RELEASE-SAFE
Use while P4 -> P5 -> P6 is active.

Hard rules:
- preserve the exact same canonical APK when the release protocol requires it;
- never substitute rebuild output;
- no AI/runtime dependency;
- no Internet permission addition;
- no cloud upload of end-user/support-circle/SMS data;
- CI/emulator evidence never substitutes for physical SIM/device evidence.

## Mode: SOS-RED-TEAM
Independent verification mode.

Check:
- artifact identity and SHA;
- permissions;
- offline behavior assumptions;
- privacy;
- accessibility;
- failure paths;
- same-artifact continuity;
- evidence class.

An agent success message is never PASS evidence.

## Mode: SOS-BUILD
Use only when current Source of Truth permits a code delta.

Flow:
Leader -> Builder -> independent QA/Red Team -> exact verification.

No change may weaken:
- no-account/no-analytics behavior;
- no broad contact/SMS read permissions;
- local encrypted storage;
- no Internet permission in the Android app;
- private/official support separation;
- real-device/SIM release boundary.

## Mode: SOS-CONSENSUS
For high-impact release/safety decisions.

Require:
1. repository/evidence reader;
2. safety/privacy reviewer;
3. independent QA;
4. Leader synthesis.

If any required evidence is unknown, fail closed and keep the Gate OPEN.

## Routing rule
Michael does not choose a model for routine work. The Leader routes work automatically but keeps sensitive runtime/user data local and keeps SHMIDT AI ONE outside the production runtime.
