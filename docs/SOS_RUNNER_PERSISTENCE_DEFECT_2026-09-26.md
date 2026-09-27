# SOS — RUNNER PERSISTENCE DEFECT — 2026-09-26

## Fresh observed state
- Remote command channel on home Windows is healthy (live pong + process/file/task reads succeeded).
- `adb.exe` is running.
- No emulator/QEMU process was present during the check.
- The previously observed single `Runner.Listener.exe` is no longer present.
- No `actions.runner.*` Windows service is registered.
- Scheduled task `SOS Ramzor Autopilot` is present, Ready, last result 0, and runs every 15 minutes through:
  `C:\ProgramData\SHMIDT_RUNTIME\sos.vbs`
  -> `C:\Users\מיכאל חיים\AppData\Local\SOS_Ramzor\Autopilot\SOS_AUTOPILOT.cmd --worker`.

## Safety decision
- Do not register a new GitHub Actions runner without proving the existing canonical runner registration path.
- Do not create a duplicate runner or request Michael to intervene.
- Continue non-runner work through Remote + GitHub.
- Before Monday P6 handoff, runner persistence must be reverified/repaired if the canonical workflow requires it.

## Frozen truth
- P5 remains FINAL/CLOSED.
- Frozen source/APK unchanged.
- No P5 relaunch, rebuild, re-sign, SMS/carrier send, payment, or false PASS occurred.


## Resolution — 2026-09-27
- Status: RESOLVED_AS_NON_BLOCKING_FOR_ACTIVE_RELEASE_CHAIN.
- The remaining active gates (physical P6 via direct Windows/ADB, API36 via direct Remote, Release Truth via GitHub, Final UI evidence) do not require a self-hosted Actions runner while Remote Desktop Commander remains healthy.
- Monday handoff was updated so runner presence is conditional on a chosen workflow actually requiring it; duplicate registration remains forbidden.
- Re-open this defect only if the direct Remote path fails and a remaining required workflow specifically needs the self-hosted runner.
