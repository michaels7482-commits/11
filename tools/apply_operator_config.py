#!/usr/bin/env python3
import subprocess
import sys

STEPS = [
    [sys.executable, "tools/apply_org_config.py"],
    [sys.executable, "tools/apply_home_config.py"],
    [sys.executable, "tools/apply_theme_config.py"],
    [sys.executable, "tools/check_org_sync.py"],
    [sys.executable, "tools/check_theme_config.py"],
    [sys.executable, "tools/check_focused_home.py"],
    [sys.executable, "tools/check_store_listing.py"],
    [sys.executable, "tools/check_support_directory_verification.py"],
]


def main() -> None:
    print("SOS operator update: applying approved text/theme/store configuration")
    for step in STEPS:
        print(f"\n==> {' '.join(step)}", flush=True)
        result = subprocess.run(step, check=False)
        if result.returncode != 0:
            print("\nOPERATOR CONFIG FAIL: no release/build should proceed from this state.", file=sys.stderr)
            raise SystemExit(result.returncode)
    print("\nOPERATOR CONFIG PASS: basic managed changes are applied and safety-checked.")
    print("Next: run python tools/preflight_all.py before any APK/AAB release.")


if __name__ == "__main__":
    main()
