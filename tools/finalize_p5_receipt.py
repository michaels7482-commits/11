#!/usr/bin/env python3
"""Fail-closed post-run audit for P5 automated-core receipts.

Never promotes full P5. It only recomputes the open-oracle list from the
observed fields so an environment-specific SKIP/UNKNOWN cannot disappear from
an older hard-coded list.
"""
from __future__ import annotations

import sys
from pathlib import Path


def parse(path: Path) -> tuple[list[str], dict[str, str]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    values: dict[str, str] = {}
    for line in lines:
        if "=" in line:
            k, v = line.split("=", 1)
            values[k.strip()] = v.strip()
    return lines, values


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: finalize_p5_receipt.py <P5_AUTOMATED_CORE_RECEIPT.txt>")
    path = Path(sys.argv[1])
    if not path.is_file():
        raise SystemExit(f"P5_RECEIPT_AUDIT_FAIL: missing {path}")
    lines, v = parse(path)
    if v.get("result") != "PASS" or v.get("kind") != "P5_AUTOMATED_CORE":
        raise SystemExit("P5_RECEIPT_AUDIT_FAIL: receipt is not a PASS automated-core receipt")
    if v.get("p5_pass_claimed") != "0":
        raise SystemExit("P5_RECEIPT_AUDIT_FAIL: automated core must never claim full P5")

    remaining = [
        "widget_runtime_tap",
        "static_shortcut_launcher_gesture",
        "talkback_explicit",
    ]
    checks = {
        "rtl_explicit": "rtl_explicit",
        "whatsapp_absent_explicit": "whatsapp_absent_explicit",
        "no_sms_handler_explicit": "no_sms_handler_explicit",
        "permission_denied_safe_fallback": "permission_denied_safe_fallback",
        "static_shortcut_target_runtime": "static_shortcut_target_runtime",
    }
    for key, oracle in checks.items():
        if v.get(key) != "PASS":
            remaining.append(oracle)

    # Stable order, no duplicate gaps.
    seen: set[str] = set()
    remaining = [x for x in remaining if not (x in seen or seen.add(x))]
    out: list[str] = []
    replaced = False
    for line in lines:
        if line.startswith("remaining_oracles="):
            out.append("remaining_oracles=" + ",".join(remaining))
            replaced = True
        elif line.startswith("receipt_audit="):
            continue
        else:
            out.append(line)
    if not replaced:
        out.append("remaining_oracles=" + ",".join(remaining))
    out.append("receipt_audit=PASS")
    path.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print("P5_RECEIPT_AUDIT_PASS remaining=" + ",".join(remaining))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
