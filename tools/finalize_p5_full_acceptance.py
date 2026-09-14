#!/usr/bin/env python3
"""Create canonical P5_ACCEPTANCE.txt only from complete exact-SHA evidence.

This validator cannot manufacture human UI evidence. It fail-closes unless the
three host/user-interaction oracles were explicitly recorded against the same
verified APK, and all automatable emulator oracles already passed.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

EXPECTED_SHA = "2f7488a33ceea6a96c7137765b267ee82b5de3b7"


def kv(path: Path) -> dict[str, str]:
    if not path.is_file():
        raise SystemExit(f"P5_FINALIZE_FAIL: missing {path}")
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def require(v: dict[str, str], key: str, expected: str = "PASS") -> None:
    if v.get(key) != expected:
        raise SystemExit(f"P5_FINALIZE_FAIL: {key}={v.get(key)!r}, expected {expected!r}")


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: finalize_p5_full_acceptance.py <P4 evidence dir>")
    root = Path(sys.argv[1])
    if not root.is_dir():
        raise SystemExit("P5_FINALIZE_FAIL: evidence directory missing")

    p4 = kv(root / "status.txt")
    require(p4, "result")
    repro = kv(root / "REPRODUCIBILITY.txt")
    require(repro, "REPRODUCIBILITY_PASS", "1")
    source_sha = (root / "SOURCE_COMMIT.txt").read_text(encoding="utf-8").strip().lower()
    if source_sha != EXPECTED_SHA:
        raise SystemExit(f"P5_FINALIZE_FAIL: source SHA {source_sha} != {EXPECTED_SHA}")
    meta = json.loads((root / "ARTIFACT_VERIFICATION.json").read_text(encoding="utf-8"))
    expected_meta = {
        "result": "PASS",
        "schemaVersion": 3,
        "buildToolsVersion": "36.0.0",
        "zipalign16k": "PASS",
        "aabSignatureState": "UNSIGNED_VERIFIED",
        "playUploadReady": False,
    }
    for key, expected in expected_meta.items():
        if meta.get(key) != expected:
            raise SystemExit(f"P5_FINALIZE_FAIL: artifact {key} mismatch")
    apks = list(root.glob("LO_MEHAKIM_SOS_TEST_*.apk"))
    if len(apks) != 1 or apks[0].stat().st_size <= 0:
        raise SystemExit("P5_FINALIZE_FAIL: expected exactly one nonempty test APK")
    apk_sha = hashlib.sha256(apks[0].read_bytes()).hexdigest()
    if apk_sha.lower() != str(meta["apk"]["sha256"]).lower():
        raise SystemExit("P5_FINALIZE_FAIL: APK hash mismatch")

    route = kv(root / "P5_ROUTE" / "P5_ROUTE_RECEIPT.txt")
    require(route, "result")
    require(route, "source_sha", source_sha)
    for key in (
        "launcher_to_home",
        "home_red_to_quickhelp",
        "static_shortcut_exact_rc_contract",
        "static_shortcut_target_runtime",
        "widget_exact_rc_static_contract",
    ):
        require(route, key)

    core = kv(root / "P5_EMULATOR" / "P5_AUTOMATED_CORE_RECEIPT.txt")
    require(core, "result")
    require(core, "kind", "P5_AUTOMATED_CORE")
    require(core, "p5_pass_claimed", "0")
    require(core, "source_sha", source_sha)
    require(core, "receipt_audit")
    for key in (
        "install",
        "launcher_home",
        "private_red_exact_target",
        "encrypted_persistence_restart",
        "one_tap_target_persisted",
        "permission_denied_safe_fallback",
        "large_text_130",
        "dark_mode",
        "permission_surface",
        "widget_exact_rc_static_contract",
        "static_shortcut_exact_rc_contract",
        "static_shortcut_target_runtime",
        "rtl_explicit",
        "whatsapp_absent_explicit",
        "no_sms_handler_explicit",
    ):
        require(core, key)

    no_sim = kv(root / "P5_NO_SIM" / "P5_NO_SIM_RECEIPT.txt")
    require(no_sim, "result")
    require(no_sim, "source_sha", source_sha)
    require(no_sim, "no_sim_or_no_default_sms")
    require(no_sim, "sms_sent_by_test", "0")

    human = kv(root / "P5_HUMAN_UI.txt")
    require(human, "result")
    require(human, "source_sha", source_sha)
    require(human, "apk_sha256", apk_sha)
    require(human, "widget_runtime_tap")
    require(human, "static_shortcut_launcher_gesture")
    require(human, "talkback_explicit")
    require(human, "sms_sent_by_test", "0")

    # No automated receipt may silently retain another unresolved oracle.
    remaining = [x for x in core.get("remaining_oracles", "").split(",") if x]
    allowed_human = {"widget_runtime_tap", "static_shortcut_launcher_gesture", "talkback_explicit"}
    unexpected = sorted(set(remaining) - allowed_human)
    if unexpected:
        raise SystemExit("P5_FINALIZE_FAIL: unresolved automated oracles: " + ",".join(unexpected))

    lines = [
        "result=PASS",
        "full_p5=1",
        "validator_schema=1",
        f"source_sha={source_sha}",
        f"apk_sha256={apk_sha}",
        "launcher_home=PASS",
        "home_red_to_quickhelp=PASS",
        "widget_to_quickhelp=PASS",
        "static_shortcut_to_home=PASS",
        "rtl=PASS",
        "dark_mode=PASS",
        "text_130=PASS",
        "talkback=PASS",
        "permission_denied=PASS",
        "no_sim_or_no_default_sms=PASS",
        "no_sms_handler=PASS",
        "whatsapp_absent=PASS",
        "exact_red_target=PASS",
        "encrypted_persistence=PASS",
        "sms_sent_by_p5=0",
        "physical_authority=0",
        "inputs=P5_ROUTE/P5_ROUTE_RECEIPT.txt,P5_EMULATOR/P5_AUTOMATED_CORE_RECEIPT.txt,P5_NO_SIM/P5_NO_SIM_RECEIPT.txt,P5_HUMAN_UI.txt",
    ]
    (root / "P5_ACCEPTANCE.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"P5_FULL_ACCEPTANCE_PASS source_sha={source_sha} apk_sha256={apk_sha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
