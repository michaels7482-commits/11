#!/usr/bin/env python3
import json
import sys
from pathlib import Path

CFG = Path("org-config/emergency-channels-he.json")

def fail(message: str) -> None:
    print(f"EMERGENCY CHANNELS GATE FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)

def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)

def main() -> None:
    require(CFG.is_file(), f"missing {CFG}")
    try:
        data = json.loads(CFG.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"invalid JSON: {exc}")

    require(data.get("schemaVersion") == 1, "unsupported schemaVersion")
    require(data.get("scope") == "RED_ONLY", "automatic emergency extensions must remain RED-only")

    defaults = data.get("defaults", {})
    require(defaults.get("sendPrimaryAlertImmediately") is True, "primary RED alert may not wait")
    require(defaults.get("neverWaitForLocationBeforePrimaryAlert") is True, "location may not block the primary alert")
    require(defaults.get("neverChangeRecipientSilently") is True, "recipient may never change silently")

    sms = data.get("sms", {})
    require(sms.get("duplicateGuardRequired") is True, "direct SMS requires duplicate guard")
    require(sms.get("preparedComposerFallback") is True, "SMS composer fallback required")

    wa = data.get("whatsapp", {})
    require(wa.get("automaticPersonalWhatsAppSend") is False, "personal WhatsApp may not be claimed as auto-send")
    require(wa.get("installedAppMode") == "prefilled-user-send", "installed WhatsApp mode must remain user-send")
    business = wa.get("businessPlatformFutureOption", {})
    require(business.get("recipientExplicitOptInRequired") is True, "WhatsApp Business recipient opt-in required")
    require(business.get("backendRequired") is True, "WhatsApp Business auto-send must stay server-side")
    require(business.get("mustNotBeSoleEmergencyChannel") is True, "WhatsApp Business may not be sole emergency channel")

    app_alert = data.get("appEmergencyAlert", {})
    require(app_alert.get("recipientMustInstallApp") is True, "app alert requires recipient app")
    require(app_alert.get("pairingRequired") is True, "app alert requires pairing")
    require(app_alert.get("transport") == "FCM_HIGH_PRIORITY", "app alert transport must be high-priority FCM")
    require(app_alert.get("deliveryAck") is True, "device receipt ACK required")
    require(app_alert.get("readAckClaim") is False, "never claim read/seen without evidence")
    fsi = app_alert.get("fullScreenIntent", {})
    require(fsi.get("default") is False, "full-screen intent must not be default")

    loc = data.get("redLocation", {})
    require(loc.get("enabled") is True, "RED location feature expected")
    require(loc.get("userOptInDuringCalmSetupRequired") is True, "location requires calm-setup opt-in")
    require(loc.get("backgroundLocation") is False, "background tracking is forbidden")
    require(loc.get("redOnly") is True, "location auto-share must remain RED-only")
    require(loc.get("requestModel") == "foreground-one-shot", "location must remain foreground one-shot")
    require(loc.get("primaryAlertMustNotWait") is True, "location may not delay SOS")

    safety = data.get("safety", {})
    for key in (
        "officialEmergencyServicesNeverAutoSelected",
        "noSilentRecipientSubstitution",
        "noRepeatedDirectSmsWithoutGuard",
        "noClaimOfDeliveryOrReadWithoutEvidence",
        "noBackgroundTracking",
        "noLocationRequiredToTriggerRed",
        "notAReplacementForEmergencyServices",
    ):
        require(safety.get(key) is True, f"safety invariant must stay true: {key}")

    print("EMERGENCY CHANNELS GATE PASS: RED multi-channel + one-shot location remain fail-safe and policy-aware")

if __name__ == "__main__":
    main()
