from pathlib import Path
import json

root = Path(__file__).resolve().parents[1]
quick = (root / "app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java").read_text(encoding="utf-8")
main = (root / "app/src/main/java/app/lomehakim/pilot/MainActivity.java").read_text(encoding="utf-8")
config = (root / "app/src/main/java/app/lomehakim/pilot/AppConfig.java").read_text(encoding="utf-8")
call_link = (root / "app/src/main/java/app/lomehakim/pilot/WhatsAppVideoCallLink.java").read_text(encoding="utf-8")
ui_map = json.loads((root / "docs/SOS_UI_INTERACTION_MAP_V1.json").read_text(encoding="utf-8"))

required = [
    "manager.sendTextMessage(",
    "הפעל עזרה — SMS + WhatsApp מוכן",
    "🎥 וידאו WhatsApp · פתח לצ׳אט",
    "ONE_PRESS_WHATSAPP_VIDEO_HANDOFF=CHAT_READY",
    "לחץ/י שם על סמל המצלמה",
    "https://wa.me/",
]
for token in required:
    if token not in quick:
        raise SystemExit(f"WHATSAPP_VIDEO_HANDOFF_GATE_FAIL missing={token}")

for token in (
    "ONE_PRESS_WHATSAPP_VIDEO_HANDOFF=CALL_LINK_READY",
    "WhatsAppVideoCallLink.canonicalize",
    "💬 קשר עכשיו · צ׳אט · וידאו · שיחה",
):
    if token not in quick:
        raise SystemExit(f"WHATSAPP_VIDEO_HANDOFF_GATE_FAIL missing quick={token}")

for token in (
    "whatsappVideoCallLink",
    "WhatsAppVideoCallLink.canonicalize",
    'box.addView(dialogText("קשר עכשיו", 22, Typeface.BOLD));',
    "🎥  וידאו WhatsApp  ·  פתח לצ׳אט",
    "☎  שיחה ל־",
    "private void showLiveConnectOptions",
):
    if token not in main + config:
        raise SystemExit(f"WHATSAPP_VIDEO_HANDOFF_GATE_FAIL missing configured-link={token}")

for token in (
    'HOST = "call.whatsapp.com"',
    '"video".equalsIgnoreCase',
    '[A-Za-z0-9_-]{8,128}',
):
    if token not in call_link:
        raise SystemExit(f"WHATSAPP_VIDEO_HANDOFF_GATE_FAIL weak call-link validation={token}")

for forbidden in ("whatsapp://call", "whatsapp://video", "video_call://", "CALL_VIDEO"):
    if forbidden in quick:
        raise SystemExit(f"WHATSAPP_VIDEO_HANDOFF_GATE_FAIL unsupported_direct_call={forbidden}")

node = next((n for n in ui_map.get("nodes", []) if n.get("id") == "whatsapp-video-handoff"), None)
if not node:
    raise SystemExit("WHATSAPP_VIDEO_HANDOFF_GATE_FAIL missing interaction-map node")
if node.get("directVideoStartSupported") is not False:
    raise SystemExit("WHATSAPP_VIDEO_HANDOFF_GATE_FAIL direct video truth must remain false")

call_node = next((n for n in ui_map.get("nodes", []) if n.get("id") == "whatsapp-call-link"), None)
if not call_node or call_node.get("configuredLinkOpenSupported") is not True:
    raise SystemExit("WHATSAPP_VIDEO_HANDOFF_GATE_FAIL configured call-link node missing")
if call_node.get("programmaticCreationSupported") is not False:
    raise SystemExit("WHATSAPP_VIDEO_HANDOFF_GATE_FAIL must not claim call-link creation API")

live = next((n for n in ui_map.get("nodes", []) if n.get("id") == "live-connect-sheet"), None)
if not live:
    raise SystemExit("WHATSAPP_VIDEO_HANDOFF_GATE_FAIL compact live-connect node missing")
if live.get("homeScreenVisible") is not False:
    raise SystemExit("WHATSAPP_VIDEO_HANDOFF_GATE_FAIL live-connect must stay off home screen")
if live.get("preservesTrafficLightMinimalism") is not True:
    raise SystemExit("WHATSAPP_VIDEO_HANDOFF_GATE_FAIL traffic-light minimalism contract missing")

rules = ui_map.get("rules", {})
if rules.get("redSmsMayDispatchDirectlyWhenSendSmsGranted") is not True:
    raise SystemExit("WHATSAPP_VIDEO_HANDOFF_GATE_FAIL SMS direct-send rule missing")
if rules.get("whatsappMessageSendRemainsUserMediated") is not True:
    raise SystemExit("WHATSAPP_VIDEO_HANDOFF_GATE_FAIL WhatsApp mediation rule missing")
if rules.get("whatsappVideoMustNotClaimUnsupportedAutoCall") is not True:
    raise SystemExit("WHATSAPP_VIDEO_HANDOFF_GATE_FAIL video truth rule missing")

print("WHATSAPP_VIDEO_HANDOFF_GATE_PASS")
