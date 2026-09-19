#!/usr/bin/env python3
import json
import sys
from pathlib import Path

CFG=Path("org-config/trusted-responders-he.json")

def fail(msg):
    print(f"TRUSTED_RESPONDER_GATE_FAIL: {msg}", file=sys.stderr)
    raise SystemExit(1)

def req(cond,msg):
    if not cond: fail(msg)

def main():
    req(CFG.is_file(), f"missing {CFG}")
    try:
        d=json.loads(CFG.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"invalid JSON: {exc}")

    req(d.get("schemaVersion")==1, "unsupported schemaVersion")
    req(d.get("redOnly") is True, "trusted responder network must remain RED-only")

    activation=d.get("activation") or {}
    for key in (
        "requiresUserPreselection",
        "requiresResponderOptIn",
        "requiresPairingOrVerifiedEndpoint",
        "neverAutoAddOfficialService",
        "neverAutoEscalateToUnknownRecipient",
    ):
        req(activation.get(key) is True, f"activation invariant must stay true: {key}")

    org=d.get("organizationResponder") or {}
    for key in (
        "requiresWrittenOperationalAgreement",
        "requiresAvailabilityDeclaration",
        "requiresEscalationProtocol",
        "requiresPrivacyTerms",
        "requiresDataRetentionTerms",
        "requiresTestEndpoint",
        "mustNotBePresentedAs911Equivalent",
    ):
        req(org.get(key) is True, f"organization responder invariant must stay true: {key}")

    ack=d.get("acknowledgement") or {}
    req(ack.get("humanReadClaimRequiresExplicitAction") is True, "human read/accept claim requires explicit action")
    req(ack.get("noAckIsNotSafety") is True, "absence of ACK must never be treated as safety")

    esc=d.get("escalation") or {}
    req(esc.get("parallelNotSerial") is True, "RED channels/responders should fail independently, not block serially")
    req(esc.get("primaryAlertMustNotWaitForVolunteer") is True, "primary RED alert may not wait for volunteer dispatch")
    req(esc.get("allowMultiplePreauthorizedResponders") is True, "multiple preauthorized responders must remain possible")

    safety=d.get("safety") or {}
    for key in (
        "notMedicalDiagnosis",
        "notGuaranteedRescue",
        "notReplacementForEmergencyServices",
        "noSilentRecipientSubstitution",
        "noLocationWithoutPriorOptIn",
    ):
        req(safety.get(key) is True, f"safety invariant must stay true: {key}")

    payload=d.get("alertPayload") or {}
    forbidden=set(payload.get("neverIncludeByDefault") or [])
    req("diagnosis" in forbidden, "diagnosis must not be included by default")
    req("medical_record" in forbidden, "medical record must not be included by default")
    req("full_contact_book" in forbidden, "contact book must not be included by default")

    print("TRUSTED_RESPONDER_GATE_PASS: RED responders require opt-in, verified endpoints, privacy and fail-safe semantics")

if __name__=="__main__":
    main()
