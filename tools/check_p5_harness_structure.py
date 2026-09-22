#!/usr/bin/env python3
from pathlib import Path
import re, sys

P=Path("ci/p5_emulator_from_p4.sh")
R=Path("ci/p5_receipt_contract_check.sh")
s=P.read_text(encoding="utf-8")
r=R.read_text(encoding="utf-8")

def req(cond,msg):
    if not cond:
        raise SystemExit("P5 HARNESS STRUCTURE FAIL: "+msg)

req(s.count('python3 - "$OUT/P5_RECEIPT.json"') == 1, "receipt generation must occur exactly once")
req(s.count('bash "$ROOT/ci/p5_receipt_contract_check.sh" "$OUT/P5_RECEIPT.json" --runtime-only') == 1, "runtime receipt contract check must occur exactly once")
req(s.count('echo "P5_FROM_P4_RUNTIME_PASS_PENDING_VISUAL ') == 1, "runtime-pass/pending-visual marker must occur exactly once")
req('P5_FROM_P4_PASS ' not in s, "runtime harness must not print a final P5 PASS marker")
req(s.count('P5_VISUAL_STATE.txt') == 1, "visual-state evidence must be written exactly once")
req(s.count("grep -Eiq '^Night mode:[[:space:]]*yes'") == 1, "dark-mode observed assertion must occur exactly once")
req(s.count('FONT_SCALE_OBSERVED=') == 1, "font-scale observed readback must occur exactly once")
req('\"fontScaleObserved\": float(font_scale)' in s, "receipt must bind observed font scale")
req('\"nightModeObserved\": night_mode' in s, "receipt must bind observed night mode")
req('\"realSmsSent\": False' in s, "receipt must bind no real SMS")
helper_idx=r.find("def sha256(path: Path)")
first_use_idx=r.find("receipt_sha=sha256(p)")
req(helper_idx >= 0 and first_use_idx >= 0 and helper_idx < first_use_idx,
    "FINAL receipt hash helper must be defined before first use")

lines=[x for x in s.splitlines() if x.strip() and not x.lstrip().startswith("#")]
pass_idx=next((i for i,x in enumerate(lines) if 'echo "P5_FROM_P4_RUNTIME_PASS_PENDING_VISUAL ' in x),None)
req(pass_idx is not None, "runtime-pass/pending-visual marker missing")
req(pass_idx == len(lines)-1, "no executable gate/code may follow runtime marker")

# Reject the exact corruption class that previously split the dark-mode regex.
for line in s.splitlines():
    if "grep -Eiq '^Night mode:" in line:
        req("' || fail " in line, "dark-mode assertion must be syntactically closed and fail-closed on one line")

print("P5 HARNESS STRUCTURE PASS: runtime receipt is validated separately; final P5 PASS remains visual-review gated")
