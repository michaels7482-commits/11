from pathlib import Path
import json

root = Path(__file__).resolve().parents[1]
quick = (root / "app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java").read_text(encoding="utf-8")
ui_map = json.loads((root / "docs/SOS_UI_INTERACTION_MAP_V1.json").read_text(encoding="utf-8"))

required = [
    "manager.sendTextMessage(",
    "SOS — SMS אוטומטי + WhatsApp מוכן",
    "וידאו WhatsApp — פתח לצ׳אט",
    "ONE_PRESS_WHATSAPP_VIDEO_HANDOFF=CHAT_READY",
    "לחץ/י שם על סמל המצלמה",
    "https://wa.me/",
]
for token in required:
    if token not in quick:
        raise SystemExit(f"WHATSAPP_VIDEO_HANDOFF_GATE_FAIL missing={token}")

for forbidden in ("whatsapp://call", "whatsapp://video", "video_call://", "CALL_VIDEO"):
    if forbidden in quick:
        raise SystemExit(f"WHATSAPP_VIDEO_HANDOFF_GATE_FAIL unsupported_direct_call={forbidden}")

node = next((n for n in ui_map.get("nodes", []) if n.get("id") == "whatsapp-video-handoff"), None)
if not node:
    raise SystemExit("WHATSAPP_VIDEO_HANDOFF_GATE_FAIL missing interaction-map node")
if node.get("directVideoStartSupported") is not False:
    raise SystemExit("WHATSAPP_VIDEO_HANDOFF_GATE_FAIL direct video truth must remain false")

rules = ui_map.get("rules", {})
if rules.get("redSmsMayDispatchDirectlyWhenSendSmsGranted") is not True:
    raise SystemExit("WHATSAPP_VIDEO_HANDOFF_GATE_FAIL SMS direct-send rule missing")
if rules.get("whatsappMessageSendRemainsUserMediated") is not True:
    raise SystemExit("WHATSAPP_VIDEO_HANDOFF_GATE_FAIL WhatsApp mediation rule missing")
if rules.get("whatsappVideoMustNotClaimUnsupportedAutoCall") is not True:
    raise SystemExit("WHATSAPP_VIDEO_HANDOFF_GATE_FAIL video truth rule missing")

print("WHATSAPP_VIDEO_HANDOFF_GATE_PASS")
