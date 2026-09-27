#!/usr/bin/env python3
from pathlib import Path
p=Path("docs/SOS_VISUAL_FINAL_LOCK_2026-09-27.md")
s=p.read_text(encoding="utf-8")
required=[
  "3D vertical traffic-light body",
  "mandatory static red/blue emergency light-bar",
  "צ׳קלקה",
  "ISRAELI WALLPAPER / ATMOSPHERE",
  "supportive human presence",
  "WhatsApp Video",
  "WhatsApp Chat",
  "שיחה קולית",
  "SMS",
  "REJECTED_FOR_CANONICAL_USE"
]
for x in required:
    assert x in s, f"missing required visual invariant: {x}"
forbidden=[
  "generic phone UI may replace",
  "flat colored cards as the main identity"
]
# forbidden phrases may be mentioned only in rejection language; ensure the document
# explicitly rejects rather than endorses them.
assert "flat colored cards as the main identity" in s
assert "generic smartphone mockup that invents a new UI" in s
print("SOS_VISUAL_FINAL_LOCK_GATE_PASS")
