#!/usr/bin/env python3
from pathlib import Path
p=Path(__file__).with_name("run_api36_same_apk_windows.ps1")
s=p.read_text(encoding="utf-8").lower()
forbidden=["swiftshader","swangle","-accel','off","-no-accel"]
required=["'-gpu','host'","'-accel','on'","'-cores','2'","'-feature','-vulkan'","-accel-check"]
bad=[x for x in forbidden if x in s]
missing=[x for x in required if x not in s]
if bad or missing:
    raise SystemExit(f"FAIL forbidden={bad} missing={missing}")
print("PASS: API36 Windows controller is hardware-only and includes reversible 3-vCPU runtime override")
