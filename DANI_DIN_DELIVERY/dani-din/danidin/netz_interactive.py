"""נץ — isolated, zero-spend *fixture* interaction proof for Dani-Din V101.

This module intentionally does NOT enable public-site browsing, credentials,
form submissions, payments, or filesystem/operating-system access. It proves
that JavaScript, buttons, text fields and DOM readback can operate with an
isolated Chromium context and blocked network traffic. It is NOT installed.

Security boundary: the caller supplies synthetic/public-safe fixture HTML only.
Browser-level request interception is NOT a substitute for an OS firewall.
"""
from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path
import re
from typing import Any

from playwright.async_api import async_playwright


class NetzPolicyError(ValueError):
    """An action violates a bounded, read-only local fixture policy."""


_ACTIONS = {"click", "fill", "read"}
_FIELD_TYPES = {"text", "search"}
_SELECTOR_BAD = re.compile(r"(?:javascript:|xpath=|\beval\b|:has\(|>>|\x00)", re.I)
_PRIVATE_SELECTOR = re.compile(r"(?:password|secret|token|credit|payment|card|delete|submit|send|publish|העלה|שלח|מחק|סיסמה)", re.I)


def validate_actions(actions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not isinstance(actions, list) or len(actions) > 15:
        raise NetzPolicyError("At most 15 bounded fixture actions are supported")
    checked: list[dict[str, Any]] = []
    for action in actions:
        if not isinstance(action, dict) or action.get("type") not in _ACTIONS:
            raise NetzPolicyError("Only click, fill and read are supported")
        keys = {"type", "selector", "value"} if action["type"] == "fill" else {"type", "selector"}
        if set(action) != keys:
            raise NetzPolicyError("Unexpected or missing action fields")
        selector = action["selector"]
        if (not isinstance(selector, str) or not 1 <= len(selector) <= 140
                or _SELECTOR_BAD.search(selector) or _PRIVATE_SELECTOR.search(selector)):
            raise NetzPolicyError("Unsupported or sensitive CSS selector")
        if action["type"] == "fill":
            value = action["value"]
            if not isinstance(value, str) or len(value) > 400 or "\x00" in value:
                raise NetzPolicyError("Fixture text is too large or invalid")
        checked.append(dict(action))
    return checked


async def interact_fixture(
    html: str,
    actions: list[dict[str, Any]],
    *,
    executable_path: str | None = None,
    owner_approved_fixture: bool = False,
    screenshot: bool = False,
) -> dict[str, Any]:
    """Execute approved interactions on ephemeral synthetic HTML, with NO egress.

    The caller must authenticate the owner and confirm that input is a safe
    synthetic fixture. Never pass text taken from personal documents or sites.
    Playwright and its Chromium executable must already be installed locally.
    """
    if not owner_approved_fixture:
        raise NetzPolicyError("Synthetic fixture must be approved by the owner boundary")
    if not isinstance(html, str) or len(html.encode("utf-8")) > 120_000:
        raise NetzPolicyError("Fixture HTML must be at most 120KB")
    actions = validate_actions(actions)
    if executable_path is not None:
        exe = Path(executable_path)
        if not exe.is_absolute() or not exe.is_file():
            raise NetzPolicyError("Chromium must be a pre-existing absolute executable")
    blocked = 0
    finished: list[dict[str, Any]] = []

    async with async_playwright() as playwright:
        opts: dict[str, Any] = {"headless": True, "chromium_sandbox": True, "timeout": 12_000}
        if executable_path:
            opts["executable_path"] = executable_path
        browser = await playwright.chromium.launch(**opts)
        try:
            context = await browser.new_context(
                java_script_enabled=True,
                service_workers="block",
                accept_downloads=False,
                permissions=[],
                locale="he-IL",
                viewport={"width": 1152, "height": 768},
                bypass_csp=False,
            )
            try:
                async def deny_request(route):
                    nonlocal blocked
                    blocked += 1
                    await route.abort("blockedbyclient")

                await context.route("**/*", deny_request)
                if not hasattr(context, "route_web_socket"):
                    raise NetzPolicyError("Playwright WebSocket routing is unavailable; refusing JavaScript mode")

                async def deny_ws(ws):
                    nonlocal blocked
                    blocked += 1
                    await ws.close()

                await context.route_web_socket("**/*", deny_ws)
                # No inherited login cookies or user browser profile.
                page = await context.new_page()
                page.set_default_timeout(2000)
                await page.set_content(html, wait_until="domcontentloaded", timeout=5000)
                await page.wait_for_timeout(40)
                if page.is_closed() or page.url not in {"about:blank", ""}:
                    raise NetzPolicyError("Unexpected navigation")
                if len(context.pages) != 1:
                    raise NetzPolicyError("Popups are not allowed")

                for action in actions:
                    locator = page.locator(action["selector"])
                    if await locator.count() != 1 or not await locator.is_visible():
                        raise NetzPolicyError("Selector must point to one visible element")
                    descriptor = await locator.evaluate("""e => ({
                        tag: e.tagName.toLowerCase(),
                        type: (e.getAttribute('type') || '').toLowerCase(),
                        in_form: !!e.closest('form'),
                        sensitive: ['password','hidden','file','submit'].includes((e.getAttribute('type')||'').toLowerCase()),
                        has_target: e.hasAttribute('formaction') || e.hasAttribute('href'),
                        name: (e.getAttribute('name')||'').slice(0,60)
                    })""")
                    if descriptor["in_form"] or descriptor["sensitive"] or descriptor["has_target"]:
                        raise NetzPolicyError("Forms, links, downloads and sensitive actions are disabled")
                    if _PRIVATE_SELECTOR.search(descriptor["name"]):
                        raise NetzPolicyError("Sensitive field name is disabled")
                    if action["type"] == "click":
                        if descriptor["tag"] != "button" or descriptor["type"] not in {"", "button"}:
                            raise NetzPolicyError("Only non-form plain buttons can be clicked")
                        await locator.click(timeout=2000)
                        finished.append({"type": "click", "selector": action["selector"]})
                    elif action["type"] == "fill":
                        if not ((descriptor["tag"] == "input" and descriptor["type"] in _FIELD_TYPES)
                                or descriptor["tag"] == "textarea"):
                            raise NetzPolicyError("Only ordinary text fields may be filled")
                        await locator.fill(action["value"], timeout=2000)
                        finished.append({"type": "fill", "selector": action["selector"],
                                         "value_sha256": hashlib.sha256(action["value"].encode()).hexdigest()})
                    else:
                        finished.append({"type": "read", "selector": action["selector"],
                                         "text": (await locator.inner_text())[:1000]})
                    if page.is_closed() or len(context.pages) != 1 or page.url not in {"about:blank", ""}:
                        raise NetzPolicyError("Unexpected navigation or popup")

                if page.is_closed() or page.url not in {"about:blank", ""} or len(context.pages) != 1:
                    raise NetzPolicyError("Unexpected final browser state")
                dom = await page.content()
                png = await page.screenshot(full_page=False) if screenshot else b""
                return {
                    "status": "VERIFIED_FIXTURE_ONLY",
                    "mode": "local_javascript_interactive",
                    "synthetic_fixture": True,
                    "browser_network_allowed": False,
                    "chromium_sandbox_requested": True,
                    "user_browser_profile_used": False,
                    "scripts_enabled": True,
                    "owner_approved_fixture": True,
                    "actions": finished,
                    "blocked_network_requests": blocked,
                    "dom_sha256": hashlib.sha256(dom.encode()).hexdigest(),
                    "screenshot_sha256": hashlib.sha256(png).hexdigest() if screenshot else None,
                    "title": await page.title(),
                    "dom_excerpt": (await page.locator("body").inner_text())[:2000],
                    "limitation": "No real website navigation, forms, account login or external network enabled",
                }
            finally:
                await context.close()
        finally:
            await browser.close()
