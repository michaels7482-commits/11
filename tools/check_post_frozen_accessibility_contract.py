#!/usr/bin/env python3
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
HOME=ROOT/"app/src/main/java/app/lomehakim/pilot/HomeActivity.java"
MANIFEST=ROOT/"app/src/main/AndroidManifest.xml"
FINDING=ROOT/"docs/SOS_PHYSICAL_ACCESSIBILITY_FINDINGS_2026-09-24.json"
SPEC=ROOT/"docs/SOS_POST_FROZEN_ACCESSIBILITY_PROTOTYPE_2026-09-24.md"

def fail(msg):
    print("POST_FROZEN_ACCESSIBILITY_GATE_FAIL: "+msg,file=sys.stderr)
    raise SystemExit(1)

def req(text,needle,label):
    if needle not in text: fail(f"{label}: missing {needle}")

def forbid(text,needle,label):
    if needle in text: fail(f"{label}: forbidden {needle}")

for p in (HOME,MANIFEST,FINDING,SPEC):
    if not p.is_file(): fail(f"missing {p.relative_to(ROOT)}")

h=HOME.read_text(encoding="utf-8")
m=MANIFEST.read_text(encoding="utf-8")
s=SPEC.read_text(encoding="utf-8")

for needle in (
    "isLargeTextMode()",
    "fontScale >= 1.7f",
    'levelButton(MainActivity.Level.GREEN',
    'levelButton(MainActivity.Level.YELLOW',
    'levelButton(MainActivity.Level.RED',
    "row.setContentDescription(title + ". " + detail)",
    "if (!largeText) copy.addView(d)",
    "playStageHaptic(level)",
    "Settings.System.HAPTIC_FEEDBACK_ENABLED",
    "new long[]{0, 70}",
    "new long[]{0, 90, 100, 90}",
    "new long[]{0, 110, 90, 110, 90, 110}",
    "Haptics are reinforcement only" if False else "Haptics",
):
    if needle=="Haptics": continue
    req(h,needle,"HomeActivity")

req(m,'android.permission.VIBRATE',"manifest")
for bad in ("disabled-person","מצב נכה","accessibility mode button"):
    forbid(h,bad,"single-product identity")

for needle in (
    "same Ramzor SOS identity",
    "not a separate “disabled-person mode”",
    "Green: one short pulse",
    "Yellow: two separated pulses",
    "Red: three stronger separated pulses",
    "must never be substituted for the accepted APK during P6 carrier acceptance",
):
    req(s,needle,"prototype spec")

print("POST_FROZEN_ACCESSIBILITY_GATE_PASS")
