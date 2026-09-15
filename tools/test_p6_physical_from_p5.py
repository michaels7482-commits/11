#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "ci" / "p6_physical_from_p5.sh"


def run_case(receipt: dict, apk_bytes: bytes, expect_fragment: str) -> None:
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        apk = td / "app.apk"
        receipt_path = td / "p5.json"
        apk.write_bytes(apk_bytes)
        receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
        env = os.environ.copy()
        # Intentionally exclude adb. Invalid identity cases must fail before the
        # physical-device dependency; a valid binding must advance to adb gate.
        env["PATH"] = "/usr/bin:/bin"
        proc = subprocess.run(
            ["bash", str(SCRIPT), str(receipt_path), str(apk)],
            cwd=ROOT,
            env=env,
            text=True,
            capture_output=True,
        )
        out = proc.stdout + proc.stderr
        if proc.returncode == 0:
            raise SystemExit(f"expected fail-closed result in synthetic no-adb case, got PASS:\n{out}")
        if expect_fragment not in out:
            raise SystemExit(f"expected {expect_fragment!r}, got:\n{out}")


def main() -> None:
    apk = b"synthetic-apk-for-binding-test"
    good_hash = hashlib.sha256(apk).hexdigest()

    run_case(
        {"result": "FAIL", "p5Pass": False, "apkSha256": good_hash},
        apk,
        "P5 receipt result is not PASS",
    )
    run_case(
        {"result": "PASS", "p5Pass": True, "apkSha256": "0" * 64},
        apk,
        "P5/P4 APK SHA mismatch",
    )
    run_case(
        {"result": "PASS", "p5Pass": True},
        apk,
        "P5 receipt lacks canonical APK SHA256 binding",
    )
    # A fully valid receipt/hash must get past trust-boundary validation and
    # stop only because this regression environment intentionally lacks adb.
    run_case(
        {"result": "PASS", "p5Pass": True, "apkSha256": good_hash},
        apk,
        "adb is required after P5/APK binding PASS",
    )

    print("P6_BINDING_REGRESSION_PASS")


if __name__ == "__main__":
    main()
