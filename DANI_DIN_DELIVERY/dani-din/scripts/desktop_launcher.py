#!/usr/bin/env python3
"""Start the local desktop UI using a short-lived handoff, without printing keys."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request


ROOT = Path(__file__).resolve().parents[1]


def ready(port: int) -> bool:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"http://127.0.0.1:{port}/api/ready", timeout=1) as response:
            data = json.loads(response.read(4096))
        return isinstance(data, dict) and data.get("application") == "dani-din" and data.get("api_version") == "v1"
    except (OSError, ValueError, urllib.error.URLError):
        return False


def open_ui(settings, no_browser=False):
    address = f"http://127.0.0.1:{settings.port}"
    if no_browser:
        print(f"המנוע המקומי פעיל. ממשק: {address}", flush=True)
        return
    from danidin.ui_bootstrap import issue
    nonce = issue(settings)
    # The browser command can echo its URL on failure. Pass the handoff through
    # stdin to a bounded helper, and suppress browser diagnostics containing it.
    helper = "import sys,webbrowser; sys.exit(0 if webbrowser.open(sys.stdin.read(),new=2) else 1)"
    process = None
    try:
        process = subprocess.Popen([sys.executable, "-c", helper], stdin=subprocess.PIPE,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True)
        process.communicate(address + "/#start=" + nonce, timeout=10)
        opened = process.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        if process is not None:
            process.kill()
            process.communicate()
        opened = False
    if opened:
        print("נשלחה בקשת פתיחה לדפדפן המקומי עבור דני־דין. אין צורך להעתיק מפתח כניסה.", flush=True)
    else:
        print(f"המנוע פעיל, אך לא נמצא דפדפן מערכת לפתיחה אוטומטית. ממשק: {address}", flush=True)
        print("התקנת Chromium של נץ היא אופציונלית ואינה תנאי להפעלת המנוע.", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-browser", action="store_true", help="Run the server without opening a system browser")
    args = parser.parse_args()
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    from danidin.config import Settings
    settings = Settings.from_env()
    settings.ensure()
    if ready(settings.port):
        open_ui(settings, args.no_browser)
        return 0
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(1)
        if probe.connect_ex(("127.0.0.1", settings.port)) == 0:
            raise RuntimeError("הכתובת המקומית תפוסה ביישום אחר. סגור את המופע האחר או בחר DANI_PORT אחר.")
    import uvicorn
    from danidin.api import create_app
    server = uvicorn.Server(uvicorn.Config(create_app(settings=settings), host="127.0.0.1", port=settings.port,
                                          access_log=False, log_level="info", server_header=False))
    def handoff():
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if server.started:
                open_ui(settings, args.no_browser)
                return
            if server.should_exit:
                return
            time.sleep(0.1)
    threading.Thread(target=handoff, name="local-ui-handoff", daemon=True).start()
    server.run()
    return 0 if server.started else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ImportError, OSError, ValueError, RuntimeError) as exc:
        print(f"ההפעלה נעצרה: {type(exc).__name__}: {exc}", file=sys.stderr)
        print("התקן תחילה את רכיבי Python באמצעות install.cmd או install.sh לפי README.md.", file=sys.stderr)
        raise SystemExit(1)
