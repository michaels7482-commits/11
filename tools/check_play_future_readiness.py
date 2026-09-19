#!/usr/bin/env python3
import os
import sys
import zipfile
from pathlib import Path

APK_DEFAULT = Path("app/build/outputs/apk/debug/app-debug.apk")
BUILD_GRADLE = Path("app/build.gradle")


def fail(msg: str) -> None:
    print(f"PLAY FUTURE READINESS FAIL: {msg}", file=sys.stderr)
    raise SystemExit(1)


def require(cond: bool, msg: str) -> None:
    if not cond:
        fail(msg)


def main() -> None:
    gradle = BUILD_GRADLE.read_text(encoding="utf-8")
    require(Path("tools/install_play_policy_skill.ps1").is_file(), "official Play policy skill installer wrapper missing")
    require(Path("docs/PLAY_POLICY_INSIGHTS_GATE_HE.md").is_file(), "Play policy skill gate documentation missing")
    require("compileSdk 36" in gradle, "compileSdk must remain 36+")
    require("targetSdk 36" in gradle, "targetSdk must remain 36+")
    require("buildToolsVersion '36.0.0'" in gradle, "Build Tools must stay pinned to 36.0.0 for reproducible API-36 x86_64/ARM64 builds")

    apk = Path(os.environ.get("APK_PATH", APK_DEFAULT))
    if not apk.is_file():
        print("PLAY FUTURE READINESS STATIC PASS: API 36 + Build Tools 36.0.0 verified; APK-specific checks deferred until build artifact exists")
        return

    with zipfile.ZipFile(apk) as zf:
        infos = zf.infolist()
        native = [i.filename for i in infos if i.filename.startswith("lib/") and i.filename.endswith(".so")]
        dex = [i for i in infos if i.filename.endswith(".dex")]
        total_dex = sum(i.file_size for i in dex)

    if native:
        fail("native .so files detected; explicit 16 KB ELF alignment review is required")

    # Google Play announced Feb-2027 optimization enforcement for apps with >10 MB DEX.
    # This small SOS app is expected to remain far below that threshold. If growth crosses it,
    # fail closed so R8/minification and Play Console optimization metrics are reviewed explicitly.
    ten_mb = 10 * 1024 * 1024
    if total_dex > ten_mb and "minifyEnabled true" not in gradle:
        fail(f"DEX is {total_dex} bytes (>10 MB) while release minification is not enabled")

    print(f"PLAY FUTURE READINESS PASS: native_so=0, dex_bytes={total_dex}, targetSdk=36, buildTools=36.0.0")


if __name__ == "__main__":
    main()
