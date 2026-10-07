#!/usr/bin/env python3
"""Launch the isolated Dani Din document browser from any working directory."""
from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, help="Engine data directory; use the same directory as the main engine")
    parser.add_argument("--source-id", help="Existing allowlisted engine source ID, never an arbitrary URL")
    parser.add_argument("--status", action="store_true", help="Discover availability without claiming a verified launch")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--headless", action="store_true", help="Capture actual evidence without opening a desktop window")
    mode.add_argument("--headed", action="store_true", help="Open a standalone isolated Chromium document window")
    parser.add_argument("--hold-seconds", type=int, default=None, help="Keep a headed document window open for 0..60 seconds")
    args = parser.parse_args()
    if not args.status and not args.source_id:
        parser.error("--source-id is required for capture; --status is discovery only")
    sys.path.insert(0, str(ROOT))
    from danidin.config import Settings
    from danidin.engine import Engine
    from danidin.independent_browser import IndependentBrowser, owner_capture
    settings = Settings.from_env()
    if args.data_dir:
        settings.data_dir = args.data_dir.expanduser().resolve()
    elif "DANI_DATA_DIR" not in os.environ:
        settings.data_dir = ROOT / "data"
    settings.ensure()
    engine = Engine(settings=settings)
    browser = IndependentBrowser(engine.store, settings, engine.policy, engine.permissions, engine.truth)
    if args.status:
        print(json.dumps(browser.status(), ensure_ascii=False, indent=2))
        return 0
    headed = not args.headless
    hold_seconds = args.hold_seconds if args.hold_seconds is not None else (60 if headed else 0)
    result = asyncio.run(owner_capture(engine, args.source_id, headed=headed, hold_seconds=hold_seconds))
    # Redaction is applied to launcher output as well as persisted audit events.
    print(json.dumps(engine.secrets.redact(result), ensure_ascii=False, indent=2))
    return 0 if result["available"] else 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, RuntimeError, OSError) as exc:
        # Do not echo exception content that might contain credential file values.
        print(f"Independent browser stopped: {type(exc).__name__}. Check the selected source, signed authority, and browser installation.", file=sys.stderr)
        raise SystemExit(1)
