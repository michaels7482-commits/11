#!/usr/bin/env python3
"""Zero-cost, static fail-closed policy checks for the SOS community pilot.

Run from any directory:
    python3 tools/check_sms_community_pilot.py --self-test

This protects the source contract only. It cannot prove an APK build,
device installation, message delivery, carrier acceptance, or physical P6.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
PKG = "app/src/main/java/app/lomehakim/pilot/"
SETUP = PKG + "OneTapSetupActivity.java"
QUICK = PKG + "QuickHelpActivity.java"
CONFIG = PKG + "AppConfig.java"
MAIN = PKG + "MainActivity.java"


def sources_under(root: Path) -> dict[str, str]:
    paths = [*sorted((root / "app/src/main/java").rglob("*.java")),
             *sorted((root / "app/src").rglob("AndroidManifest.xml"))]
    return {p.relative_to(root).as_posix(): p.read_text(encoding="utf-8")
            for p in paths}


def violations(files: dict[str, str]) -> list[str]:
    problems: list[str] = []
    needed = [SETUP, QUICK, CONFIG, MAIN, "app/src/main/AndroidManifest.xml"]
    for path in needed:
        if path not in files:
            problems.append("Required source missing: " + path)
    if problems:
        return problems

    java = {p: text for p, text in files.items() if p.endswith(".java")}
    manifest = {p: text for p, text in files.items()
                if p.endswith("AndroidManifest.xml")}
    for path, text in manifest.items():
        if re.search(r"<uses-permission\b[^>]*android\.permission\.SEND_SMS", text, re.S):
            problems.append("Dangerous SMS permission in " + path)
    for path, text in java.items():
        if re.search(r"\bSmsManager\b|\bsendTextMessage\s*\(|\bManifest\.permission\.SEND_SMS\b",
                     text):
            problems.append("Privileged direct-SMS source in " + path)

    quick = files[QUICK]
    setup = files[SETUP]
    config = files[CONFIG]
    main = files[MAIN]
    on_create = quick.split("private AppConfig.SupportContact explicitOneTapContact", 1)[0]

    if "openPreparedSms(oneTap)" not in on_create:
        problems.append("QuickHelp does not open the exact configured contact in composer")
    if "attemptDirectSms(" in quick or "registerSentReceiver(" in quick:
        problems.append("QuickHelp retains direct-SMS attempt/receiver")
    if ("new Intent(Intent.ACTION_SENDTO)" not in quick
            or 'Uri.parse("smsto:" + Uri.encode(contact.phone))' not in quick
            or 'i.putExtra("sms_body", config.oneTapMessage)' not in quick):
        problems.append("QuickHelp prepared SMS flow has changed")
    if "config.setOneTapContact(contact.id)" not in setup:
        problems.append("OneTapSetup must save the explicitly selected RED target")
    if ("requestPermissions(" in setup or "onRequestPermissionsResult(" in setup
            or "תפתח הודעת SMS מוכנה" not in setup
            or "כדי לשלוח יש לאשר שליחה" not in setup):
        problems.append("OneTapSetup permissionless/manual-consent contract broken")
    if "oneTapSmsEnabled = false" not in config:
        problems.append("Legacy direct-SMS preference not forced off")
    if re.search(r"\boneTapSmsEnabled\s*=\s*(?:true|root\.optBoolean)\b", config):
        problems.append("Legacy direct-SMS preference reenabled")
    if "new Intent(Intent.ACTION_SENDTO)" not in main:
        problems.append("MainActivity manual SMS fallback missing")

    return problems


def self_test(files: dict[str, str]) -> list[str]:
    mutations = [
        ("manifest permission", "app/src/main/AndroidManifest.xml",
         lambda s: s.replace("</manifest>",
            '<uses-permission android:name="android.permission.SEND_SMS"/></manifest>')),
        ("direct SMS sender", QUICK,
         lambda s: s + "\n// SmsManager direct-send path must never return\n"),
        ("implicit direct send", QUICK,
         lambda s: s.replace("openPreparedSms(oneTap)", "attemptDirectSms(oneTap)")),
        ("setup permission dialog", SETUP,
         lambda s: s + "\n// requestPermissions(Manifest.permission.SEND_SMS)\n"),
        ("misleading consent copy", SETUP,
         lambda s: s.replace("כדי לשלוח יש לאשר שליחה", "תישלח מיד")),
        ("legacy policy reenabled", CONFIG,
         lambda s: s.replace("c.oneTapSmsEnabled = false;",
                             "c.oneTapSmsEnabled = true;", 1)),
    ]
    problems: list[str] = []
    for name, path, mutate in mutations:
        changed = dict(files)
        changed[path] = mutate(files[path])
        if changed[path] == files[path]:
            problems.append("Mutation could not be applied: " + name)
        elif not violations(changed):
            problems.append("Unsafe mutation escaped detection: " + name)
    return problems


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    files = sources_under(ROOT)
    problems = violations(files)
    if args.self_test and not problems:
        problems.extend(self_test(files))
    if problems:
        for message in problems:
            print("FAIL:", message, file=sys.stderr)
        return 1
    print(f"PASS: source policy across {len(files)} Java/manifest files"
          + ("; six negative mutation probes rejected" if args.self_test else "")
          + "; Android build/S22 still unverified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
