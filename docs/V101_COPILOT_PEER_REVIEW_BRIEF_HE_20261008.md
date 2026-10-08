# HILA × DANI-DIN V101 — Independent Copilot Peer Review (2026-10-08)
Status: **SOURCE PATCH STAGED / WINDOWS TEST NOT RUN / OWNER PCS NOT MODIFIED**.
Canonical management SoT: SHMIDT V101 LIVE / ENGINE-101; this is an engineering note, not a second source of truth.

## Purpose
Independently challenge the Windows installer repair and propose the shortest reversible route to dual physical VERIFIED_PASS with **ZERO_SPEND**. Do not build a new engine, buy credits, wipe computers, or declare deployment based on Linux/VM evidence.

## Exact source
- Private repo: `michaels7482-commits/11`
- Immutable delivery commit: `3dcf101610c8516eed556f0409baa98e45e2b39e`
- Original delivery branch: `delivery/dani-din-101-0-7-20261007`
- Original ZIP: `DANI_DIN_DELIVERY/DANI_DIN_FINAL_FULL_ENGINE.zip`
- Original SHA256: `320910be1d90caf8fbfa27ae11dc9df54ff9de2e4d62e65054824231441064db`
- Isolated repair branch: `fix/v101-windows-autostart-cutover-20261008`
- Audit issue: https://github.com/michaels7482-commits/11/issues/37

## Verified obstacles
1. Both owner devices are online/paired to Remote Desktop Commander, but remote execution quota is **0%**. This is a transport quota, not proven device failure. No repeat attempts, reconnection or payment.
2. Original installer did not replace existing runtime/gateway Scheduled Tasks and could report setup success while autostart still referenced old code.
3. Original gateway installer selected newest GUID folder by CreationTimeUtc, which is not a reliable install identity.
4. Desktop launcher may call system default web browser, contradicting owner policy against touching personal Chrome.
5. Original ZIP exists in the private delivery branch; Windows target deployment and ChatGPT cloud connector are NOT verified.

## Staged source modifications (not released)
- `DANI_DIN_DELIVERY/dani-din/scripts/WindowsTaskCutover.ps1`: Windows task scoping, backup XML and SHA256, transactional re-registration, readback, rollback.
- `DANI_DIN_DELIVERY/dani-din/SETUP_WINDOWS.ps1`: single-installer mutex, fail-closed runtime autostart cutover, exact staged install receipt.
- `DANI_DIN_DELIVERY/dani-din/connection/INSTALL_AND_CONNECT.ps1`: consumes exact stage receipt rather than newest folder, gateway task cutover, PID/port identity checks, launches without browser.

## Review questions — do not rubberstamp
1. Inspect **full source** and locate correctness, security, idempotency and rollback defects in the staged repair.
2. Verify Windows PowerShell 5.1 parsing and ScheduledTasks module behavior: `Get-ScheduledTask`, `Export-ScheduledTask`, `Register-ScheduledTask -Force`, XML path comparison, `schtasks.exe` locale/exit codes, closure scope, mutex lifetime and task identity normalization.
3. Check that a backup failure prevents any mutation and that rollback provably restores the original XML/action. Never modify other accounts' tasks.
4. Check old engine/gateway ports 7475/7476: a positive HTTP test might be from a stale process. Do not kill unknown processes; design safe side-by-side probe/cutover.
5. Assess `Get-NetTCPConnection`/WMI readback availability under non-admin Windows user.
6. Require actual hardware/owner-device mapping before owner-device gate; Windows SID alone is not hardware identity.
7. Test missing Python, failed winget, network disabled, offline wheelhouse, stale data schema, corrupt backup, concurrent installers, stale receipt and absent directories.
8. Evaluate the original ZIP's checksum separately from the staged branch source; patch is **not yet incorporated into a verified distributable ZIP**.
9. Do NOT trigger hosted CI, paid agents or new credits without OWNER approval; Windows-target validation can run locally through an authorized route.
10. Propose a one-click recovery/installer only once these tests pass, with rollback, no Chrome, no reboot and no deletion.

## Output
Respond in Hebrew with: root causes classified VERIFIED/LIKELY/UNKNOWN; exact file+line defects; minimal candidate patch; Windows-specific regression commands; fail-closed release gate; executable path without Remote Desktop Commander; cost $0; what remains a genuine human gate. No claims of installation without per-machine receipts.
