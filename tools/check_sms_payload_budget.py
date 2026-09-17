#!/usr/bin/env python3
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP_CONFIG = ROOT / "app/src/main/java/app/lomehakim/pilot/AppConfig.java"
QUICK_HELP = ROOT / "app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java"


def fail(message: str) -> None:
    raise SystemExit("SMS PAYLOAD BUDGET FAIL: " + message)


def utf16_units(text: str) -> int:
    return len(text.encode("utf-16-be")) // 2


def main() -> None:
    if not APP_CONFIG.is_file() or not QUICK_HELP.is_file():
        fail("required AppConfig/QuickHelpActivity source missing")

    config = APP_CONFIG.read_text(encoding="utf-8")
    quick = QUICK_HELP.read_text(encoding="utf-8")

    # The direct one-press path currently uses one fixed emergency message. Hebrew is
    # outside GSM-7, so keep the actual payload at or below the 70 UTF-16-code-unit
    # single-segment budget instead of imposing an arbitrary UX character limit.
    match = re.search(r'String\s+oneTapMessage\s*=\s*"((?:\\.|[^"\\])*)"\s*;', config)
    if not match:
        fail("could not locate literal oneTapMessage")
    raw = match.group(1)
    try:
        message = bytes(raw, "utf-8").decode("unicode_escape") if "\\" in raw else raw
    except UnicodeDecodeError as exc:
        fail(f"oneTapMessage escape decoding failed: {exc}")

    units = utf16_units(message)
    if units > 70:
        fail(f"oneTapMessage is {units} UTF-16 units; direct Hebrew SOS must remain <=70 until multipart delivery is explicitly designed/tested")
    if not message.strip():
        fail("oneTapMessage is empty")

    required_flow = "launchCombinedHelp(oneTap, config.oneTapMessage)"
    if required_flow not in quick:
        fail("one-press direct path no longer demonstrably uses the gated oneTapMessage")

    # Current product design intentionally avoids location permissions/data in the direct
    # emergency payload. A future location feature must be a separate reviewed decision.
    for forbidden in (
        "ACCESS_FINE_LOCATION",
        "ACCESS_COARSE_LOCATION",
        "getLastKnownLocation",
        "requestLocationUpdates",
    ):
        if forbidden in quick:
            fail(f"unreviewed location behavior entered direct SOS path: {forbidden}")

    print(f"SMS PAYLOAD BUDGET PASS: oneTapMessage={units} UTF-16 units <=70; no multipart/location expansion inferred")


if __name__ == "__main__":
    main()
