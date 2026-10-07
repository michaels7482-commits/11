"""Standalone Chromium workspace for authorized, sanitized research documents.

Each launch uses a newly created profile inside DANI_DATA_DIR/browser-profile.
It never imports personal profiles, cookies, credentials, or Chrome sessions.
HTTPS is retrieved by the existing pinned SourceFetcher, never by Chromium.
"""
from __future__ import annotations

import asyncio
import hashlib
import os
from pathlib import Path
import re
import shutil
import sys
import time

from .browser import Netz, _Unavailable, chromium_executable, sanitized_document
from .policy import PolicyError, check_source_authority
from .storage import canonical_json, uid
from .truth import TruthLedger


def profile_path(settings, identity):
    """Only a fresh engine-generated session ID can select a profile location."""
    if not isinstance(identity, str) or not re.fullmatch(r"[a-f0-9]{32}", identity):
        raise PolicyError("Personal profiles and traversal paths are forbidden; use an engine session ID")
    root = settings.data_dir / "browser-profile"
    if root.is_symlink() or (hasattr(root, "is_junction") and root.is_junction()):
        raise PolicyError("Independent browser profile root must not be a symlink or junction")
    if root.exists() and not root.is_dir():
        raise PolicyError("Independent browser profile root must be a directory")
    path = root / identity
    if path.exists() or path.is_symlink():
        raise PolicyError("Independent browser requires a fresh empty profile")
    if path.resolve().parent != settings.data_dir.resolve() / "browser-profile":
        raise PolicyError("Browser profile escaped the engine data directory")
    return path


def desktop_display_available():
    return os.name == "nt" or sys.platform == "darwin" or bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


class IndependentBrowser:
    def __init__(self, store, settings, policy, permissions, truth=None):
        self.store, self.settings = store, settings
        self.policy, self.permissions = policy, permissions
        self.truth = truth or TruthLedger(store)
        self.netz = Netz(store, settings, policy)

    def status(self):
        executable = chromium_executable()
        return {"status": "OPTIONAL" if executable else "UNAVAILABLE",
                "mode": "isolated_static_document", "executable_found": bool(executable),
                "launch_verified": False, "desktop_display_available": desktop_display_available(),
                "profile_root": str(self.settings.data_dir / "browser-profile"),
                "profile_ephemeral": True, "personal_browser_profiles": False,
                "authenticated_site_sessions": False, "live_javascript_sites": False,
                "browser_network_enabled": False, "paid_services_required": False,
                "note": "Executable discovery is not a successful Chromium launch. Use an authorized capture for verified evidence."}

    def _authorize(self, source_id, lease_id, principal, expected_source=None):
        source = self.netz._source(source_id)
        check_source_authority(self.store, source)
        if expected_source is not None and any(source[field] != expected_source[field] for field in ("url", "domain")):
            raise PolicyError("Source changed during capture; create a new owner invocation")
        authority = self.permissions.check_tool(self.policy, lease_id, principal,
                                                "browser.navigate", source["domain"])
        return source, authority

    def _unavailable(self, source_id, identity, reason):
        result = {"available": False, "status": "UNAVAILABLE", "mode": "isolated_static_document",
                  "launch_verified": False, "source_id": source_id, "session_id": identity,
                  "reason": reason, "evidence": []}
        result["receipt"] = self.truth.receipt("independent_browser.capture", identity, "UNAVAILABLE",
                                               {"source_id": source_id, "reason": reason,
                                                "checks": [{"check": "chromium_launch_readback", "passed": False}]})
        self.store.event("INDEPENDENT_BROWSER_UNAVAILABLE", {"session_id": identity, "source_id": source_id,
                                                            "reason": reason}, identity)
        return result

    async def capture(self, source_id, lease_id, principal="master", *, headed=False, hold_seconds=0):
        """Capture one existing authorized source; optionally keep its window open.

        Caller authority must contain BOTH browser.navigate permission and lease.
        Read-only source authority is delegated only after that check, and is
        constrained to the selected source and caller lifetime. No URL, profile,
        browser command-line, cookie, or remote debugging argument is accepted.
        """
        if type(headed) is not bool or type(hold_seconds) is not int or not 0 <= hold_seconds <= 60:
            raise PolicyError("Headed must be boolean and hold_seconds must be an integer 0..60")
        if hold_seconds and not headed:
            raise PolicyError("A headless capture cannot keep a desktop window open")
        source, authority = self._authorize(source_id, lease_id, principal)
        if time.time() + hold_seconds + 30 >= authority["lease"]["expires_at"]:
            raise PolicyError("Caller lease must cover capture and the complete bounded window lifetime")
        identity = uid()
        # Validate the profile boundary even when a browser or display is absent.
        profile = profile_path(self.settings, identity)
        if headed and not desktop_display_available():
            return self._unavailable(source_id, identity, "A desktop display is unavailable; use a headless capture or a Windows/desktop session")
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            return self._unavailable(source_id, identity, "Playwright is not installed; install the repository's verified browser dependencies")
        try:
            async with async_playwright() as playwright:
                executable = chromium_executable(playwright)
                if not executable:
                    raise _Unavailable("Chromium is unavailable; install verified browser dependencies or configure DANI_CHROMIUM_EXECUTABLE as an existing absolute path")
                return await self._capture(playwright, executable, source, lease_id, principal,
                                           authority, identity, profile, headed, hold_seconds)
        except _Unavailable as exc:
            return self._unavailable(source_id, identity, str(exc))
        except BaseException as exc:
            self.truth.receipt("independent_browser.capture", identity, "FAILED",
                               {"source_id": source_id, "error_type": type(exc).__name__})
            self.store.event("INDEPENDENT_BROWSER_FAILED", {"session_id": identity,
                                                           "source_id": source_id, "error_type": type(exc).__name__}, identity)
            raise

    async def _capture(self, playwright, executable, source, lease_id, principal,
                       authority, identity, profile, headed, hold_seconds):
        source_id = source["id"]
        self._authorize(source_id, lease_id, principal, source)
        # Policy.grant samples the clock after this expression. Leave a margin
        # so that its signed expiry cannot drift past the exact parent expiry.
        ttl = min(120, authority["lease"]["expires_at"] - time.time() - 1)
        child_lease = self.policy.grant("independent-browser", ["source.fetch"],
                                        {"source_ids": [source_id]}, ttl=ttl)
        child_permission = None
        context = None
        created_profile = False
        try:
            child_permission = self.permissions.grant(
                "independent-browser", "source.fetch", source_id,
                expires_at=min(child_lease["expires_at"], authority["lease"]["expires_at"]),
                reason="Read-only delegation from the checked owner browser invocation")
            # Never let the delegated lease exceed the caller's exact expiry.
            if child_lease["expires_at"] > authority["lease"]["expires_at"]:
                raise PolicyError("Source delegation exceeds caller lifetime")
            self.permissions.check_tool(self.policy, child_lease["id"], "independent-browser", "source.fetch", source_id)
            document = await asyncio.to_thread(self.netz.fetcher.fetch, source, child_lease, "independent-browser")
            self._authorize(source_id, lease_id, principal, source)
            self.permissions.check_tool(self.policy, child_lease["id"], "independent-browser", "source.fetch", source_id)
            profile_path(self.settings, identity)
            profile.parent.mkdir(mode=0o700, exist_ok=True)
            if os.name != "nt":
                profile.parent.chmod(0o700)
            profile.mkdir(mode=0o700)
            created_profile = True
            self.store.event("INDEPENDENT_BROWSER_STARTED", {"session_id": identity, "source_id": source_id,
                                                            "headed": headed, "isolated": True, "browser_network_enabled": False}, identity)
            arguments = ["--disable-background-networking", "--disable-component-update", "--disable-sync",
                         "--no-first-run", "--no-default-browser-check", "--host-resolver-rules=MAP * ~NOTFOUND"]
            if headed:
                arguments.append("--app=about:blank")
            # Chromium's crash reporter/cache also stay inside the isolated
            # workspace. Provider credentials are not inherited by the browser.
            system_names = {"HOME", "PATH", "LANG", "DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "XDG_RUNTIME_DIR",
                            "TMP", "TEMP", "TMPDIR", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT",
                            "USERPROFILE", "APPDATA", "LOCALAPPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)"}
            browser_environment = {name: value for name, value in os.environ.items()
                                   if name.upper() in system_names or name.startswith("LC_")}
            browser_environment["XDG_CONFIG_HOME"] = str(profile / "xdg-config")
            browser_environment["XDG_CACHE_HOME"] = str(profile / "xdg-cache")
            try:
                context = await playwright.chromium.launch_persistent_context(
                    str(profile), executable_path=executable, headless=not headed, chromium_sandbox=True,
                    java_script_enabled=False, service_workers="block", offline=True, accept_downloads=False,
                    viewport={"width": 1280, "height": 900}, args=arguments, env=browser_environment, timeout=15000)
            except Exception as exc:
                message = str(exc)
                sandbox = any(value in message.lower() for value in ("sandbox", "namespace", "operation not permitted"))
                detail = "sandbox is blocked by the runtime" if sandbox else "verify executable and shared libraries"
                raise _Unavailable(f"Chromium could not start with sandbox enabled ({type(exc).__name__}); {detail}. Sandbox and TLS verification remain enabled") from exc
            async def reject_network(route):
                await route.abort("blockedbyclient")
            await context.route("**/*", reject_network)
            page = context.pages[0] if context.pages else await context.new_page()
            for other in list(context.pages):
                if other != page:
                    await other.close()
            async def reject_popup(popup):
                if popup != page:
                    await popup.close()
            context.on("page", reject_popup)
            page.set_default_timeout(5000)
            await page.set_content(sanitized_document(document, source["domain"]), wait_until="domcontentloaded", timeout=10000)
            self._authorize(source_id, lease_id, principal, source)
            dom = (await page.content()).encode("utf-8")
            title = await page.title()
            text = await page.locator("body").inner_text()
            screenshot = await page.screenshot(full_page=False, timeout=10000)
            readback = {"title": title, "text": text[:80000], "url": document["url"],
                        "source_sha256": hashlib.sha256(document["raw"]).hexdigest(),
                        "dom_sha256": hashlib.sha256(dom).hexdigest(),
                        "screenshot_sha256": hashlib.sha256(screenshot).hexdigest(),
                        "browser_version": context.browser.version if context.browser else "unknown",
                        "mode": "isolated_static_document", "headed": headed, "profile_ephemeral": True,
                        "browser_network_enabled": False, "javascript_enabled": False, "downloads_enabled": False}
            metadata = {key: readback[key] for key in ("url", "browser_version", "mode", "headed", "profile_ephemeral")}
            metadata.update({"session_id": identity, "source_id": source_id})
            evidence = [self.store.put_evidence(dom, "independent_browser.dom", identity, metadata, suffix=".html"),
                        self.store.put_evidence(screenshot, "independent_browser.screenshot", identity, metadata, suffix=".png"),
                        self.store.put_evidence(canonical_json(readback).encode(), "independent_browser.readback", identity, metadata, suffix=".json")]
            checks = [{"check": "real_chromium_title_readback", "passed": title == document["title"]},
                      {"check": "real_dom_readback", "passed": bool(dom) and b"<body" in dom},
                      {"check": "real_png_screenshot", "passed": screenshot.startswith(b"\x89PNG\r\n\x1a\n")},
                      *self.truth.evidence_checks([record["id"] for record in evidence])]
            if not all(check["passed"] for check in checks):
                raise PolicyError("Independent Chromium capture failed its actual readback/evidence checks")
            deadline = time.monotonic() + hold_seconds
            while hold_seconds and not page.is_closed() and time.monotonic() < deadline:
                self._authorize(source_id, lease_id, principal, source)
                await asyncio.sleep(min(0.2, max(0, deadline - time.monotonic())))
            self._authorize(source_id, lease_id, principal, source)
            receipt = self.truth.receipt("independent_browser.capture", identity, "VERIFIED",
                                         {"source_id": source_id, "mode": readback["mode"], "checks": checks,
                                          "title": title, "dom_sha256": readback["dom_sha256"],
                                          "source_sha256": readback["source_sha256"], "headed": headed},
                                         [record["id"] for record in evidence])
            self.store.event("INDEPENDENT_BROWSER_CAPTURED", {"session_id": identity, "source_id": source_id,
                                                             "receipt_id": receipt["id"], "dom_sha256": readback["dom_sha256"]}, identity)
            return {"available": True, "status": "VERIFIED", "mode": "isolated_static_document",
                    "launch_verified": True, "source_id": source_id, "session_id": identity,
                    "title": title, "headed": headed, "hold_seconds": hold_seconds,
                    "profile_ephemeral": True, "browser_network_enabled": False,
                    "readback": readback, "evidence": evidence, "receipt": receipt}
        finally:
            try:
                if context is not None:
                    await context.close()
            finally:
                try:
                    if created_profile:
                        shutil.rmtree(profile)
                finally:
                    try:
                        self.policy.revoke(child_lease["id"])
                    finally:
                        if child_permission:
                            self.permissions.revoke(child_permission["id"])


async def owner_capture(engine, source_id, *, headed=False, hold_seconds=0):
    """Local launcher owner boundary: one exact source, one bounded invocation."""
    source = engine.netz._source(source_id)
    check_source_authority(engine.store, source)
    lease, permission = engine._owner_authority("browser.navigate", source["domain"])
    try:
        engine.store.event("OWNER_NATIVE_INVOKED", {"method": "independent_browser.capture",
                                                   "capability": "browser.navigate", "resource": source["domain"],
                                                   "lease_id": lease["id"], "permission_id": permission["id"]})
        browser = IndependentBrowser(engine.store, engine.settings, engine.policy, engine.permissions, engine.truth)
        return await browser.capture(source_id, lease["id"], headed=headed, hold_seconds=hold_seconds)
    finally:
        engine.policy.revoke(lease["id"])
        engine.permissions.revoke(permission["id"])
