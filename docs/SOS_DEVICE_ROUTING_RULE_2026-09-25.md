# SOS — DEVICE ROUTING RULE
Date: 2026-09-25

Purpose: prevent false blockers caused by checking the wrong machine/device lane.

- The canonical SOS Windows host is the already-authorized home execution machine.
- During temporary S22-only mode, the S22 is physically away from that host.
- Missing S22 from home ADB is therefore EXPECTED, not a defect.
- Do not ask Michael to reconnect USB/ADB before 2026-09-28.
- A laptop may be used only if it independently appears as an authorized connected execution device; never assume access.
- P6 physical evidence must still come from the physical S22 on the approved path; no substitute device and no emulator promotion.
- Remote health and P6 device presence are separate signals and must never be conflated.
