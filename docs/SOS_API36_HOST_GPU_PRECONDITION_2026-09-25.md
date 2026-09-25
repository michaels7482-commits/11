# SOS — API36 HOST GPU PRECONDITION — 2026-09-25

Status: PASS PRECONDITION ONLY

Verified on canonical Windows host:
- GPU: NVIDIA GeForce GTX 1060 6GB
- Windows driver: 582.66 (WMI 32.0.15.8266)
- Android Emulator: 37.1.11
- API36 system image: Google Play x86_64
- WHPX: installed and usable
- accepted emulator renderer: host
- software renderers: forbidden

Fresh NVIDIA check:
- NVIDIA Security Update Driver 582.66 supports GeForce GTX 1060 on Windows 10/11.
- Therefore the current host driver is not stale relative to the latest official Pascal security-update branch observed on 2026-09-25.

Decision: APPLY — keep current driver. Do not introduce a driver upgrade/reinstall into the closeout path without new evidence.

References:
- https://www.nvidia.com/Download/driverResults.aspx/272768/en-us/1000/
- https://developer.android.com/studio/releases/emulator
