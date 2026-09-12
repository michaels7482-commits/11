#!/usr/bin/env python3
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
MAIN = (ROOT / "app/src/main/java/app/lomehakim/pilot/MainActivity.java").read_text(encoding="utf-8")
QUICK = (ROOT / "app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java").read_text(encoding="utf-8")
MANIFEST = (ROOT / "app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
GRADLE = (ROOT / "app/build.gradle").read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        print("WHATSAPP SOS GATE FAIL: " + message, file=sys.stderr)
        raise SystemExit(1)

require('https://wa.me/' in MAIN, "regular traffic-light flow lost WhatsApp click-to-chat")
require('WhatsApp — הודעה מוכנה' in MAIN, "regular traffic-light WhatsApp action missing")
require('https://wa.me/' in QUICK, "quick SOS WhatsApp click-to-chat missing")
require('com.whatsapp' in QUICK and 'com.whatsapp.w4b' in QUICK, "WhatsApp and WhatsApp Business routing missing")
require('WHATSAPP_SOS_BRIDGE_V1' in QUICK, "direct-SMS WhatsApp follow-up bridge was not applied")
require('showSmsSentOptions(target);' in QUICK, "successful direct SMS does not expose optional WhatsApp follow-up")
require('WhatsApp לא שולח אוטומטית' in QUICK, "user-control disclosure missing")
require('android.permission.INTERNET' not in MANIFEST, "WhatsApp bridge must not add app INTERNET permission")
require('whatsapp' not in GRADLE.lower(), "WhatsApp SDK/dependency detected; no-SDK click-to-chat path required")

print("WHATSAPP SOS GATE PASS: no-cost click-to-chat is explicit, targeted and user-confirmed")
