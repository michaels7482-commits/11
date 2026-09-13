#!/usr/bin/env python3
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SW = ROOT / "web/sw.js"
APP = ROOT / "web/app.js"


def fail(message: str) -> None:
    print(f"PWA UPDATE SAFETY FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def main() -> None:
    sw = SW.read_text(encoding="utf-8")
    app = APP.read_text(encoding="utf-8")

    # Safety-sensitive JS must refresh from the network whenever connectivity exists.
    # Offline use remains supported through cache fallback.
    require("async function networkFirst(request)" in sw,
            "service worker must use explicit network-first strategy")
    require("const response=await fetch(request)" in sw,
            "network must be attempted before cache fallback")
    require("const cached=await caches.match(request)" in sw,
            "offline cache fallback is missing")
    require("event.respondWith(networkFirst(event.request))" in sw,
            "same-origin GET requests are not bound to network-first")
    require("cached||fetch(" not in sw and "cached=>cached||fetch" not in sw,
            "cache-first regression detected")

    # A changed worker must take control promptly and retire older app-shell caches.
    require("self.skipWaiting()" in sw, "new safety worker does not skip waiting")
    require("self.clients.claim()" in sw, "new safety worker does not claim clients")
    require("keys.filter(k=>k!==CACHE).map(k=>caches.delete(k))" in sw,
            "old PWA caches are not retired on activation")
    require("'./app.js'" in sw, "app.js missing from offline app shell")

    cache_match = re.search(r"const CACHE='lo-mehakim-v(\d+)';", sw)
    require(cache_match is not None, "versioned SOS PWA cache name is required")
    require(int(cache_match.group(1)) >= 3,
            "cache revision predates the support-directory quarantine fix")

    # Defense in depth: the previously quarantined pending service must not be
    # present in the PWA runtime that the worker caches.
    require("halumbulance" not in app,
            "pending support service id leaked into cached PWA runtime")
    require("02-6466466" not in app and "97226466466" not in app,
            "pending support contact leaked into cached PWA runtime")

    print("PWA UPDATE SAFETY PASS: network-first refresh + offline fallback + old-cache retirement + pending-contact quarantine")


if __name__ == "__main__":
    main()
