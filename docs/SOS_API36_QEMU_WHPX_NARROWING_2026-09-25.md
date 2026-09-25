# SOS — API36 QEMU/WHPX ROOT-CAUSE NARROWING — 2026-09-25

## Confirmed
- Android Emulator 37.1.11 Stable.
- API36 Google Play x86_64 image present.
- WHPX accel-check PASS / usable.
- Host GPU path selected; software rendering forbidden and unused.
- NVIDIA GTX 1060 driver 582.66 current on Pascal security branch.
- show-kernel diagnostic: no Android guest kernel panic.
- first concrete failure: QEMU2 CPU threads + main loop hang before stable ADB device.

## vCPU A/B finding
A temporary config.ini test changed hw.cpu.ncore from 4 to 3.
Runtime still reported QEMU2 CPU0, CPU1, CPU2, CPU3.
Read-back showed hardware-qemu.ini still contains hw.cpu.ncore = 4.

Interpretation:
- config.ini alone does not control the effective runtime vCPU topology for this AVD.
- any future vCPU A/B must change/override the effective hardware layer, then read back actual runtime topology.
- the config.ini test was fully reverted to 4.
- no conclusion about 3-core behavior is claimed.

## Safe next diagnostic
Use a command-line vCPU override or a reversible aligned hardware-qemu/config test only if Android Emulator documentation supports it. Preserve WHPX + host GPU. Do not use software rendering or -accel off.

## Research basis
- Android Emulator 37.1.11 is current Stable and Google recommends WHPX on Windows.
- Google previously fixed a Windows/WHPX guest-kernel quickboot bug affecting API35/36.
- Current probe is not that failure signature; no kernel panic was observed.
