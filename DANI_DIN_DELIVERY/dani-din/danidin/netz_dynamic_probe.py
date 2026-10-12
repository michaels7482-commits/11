"""Netz JS fixture proof: real Playwright browser, zero external access.

This is a QA-only, opt-in capability probe. It MUST NOT be mistaken for
NETZ_LIVE_ACCOUNT or a secure public-website browser. It changes no live runtime.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
import hashlib
import os
import shutil
from typing import Any


PROOF_HTML = '''<!doctype html>
<html lang="he" dir="rtl">
<head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; connect-src 'none'; img-src 'none'; style-src 'unsafe-inline'; form-action 'none'; frame-src 'none'; object-src 'none'; base-uri 'none'">
<title>נץ — ניסוי JavaScript מקומי בלבד</title></head>
<body><button id="probe">בדיקה</button><output id="result">ממתין</output>
<script>
window.probeCount = 0;
document.getElementById('probe').addEventListener('click', () => {
  window.probeCount += 1;
  document.getElementById('result').textContent = 'פעיל: ' + window.probeCount;
});
window.probeNetworkDenied = false;
fetch('https://example.org/not-allowed').catch(() => {window.probeNetworkDenied = true;});
</script></body></html>'''


@dataclass(frozen=True)
class ProbePolicy:
    """A QA policy, *not* a website access authorization."""
    mode: str = 'NETZ_QA_LOCAL_FIXTURE'
    network_access: bool = False
    submit_forms: bool = False
    credentials: bool = False
    downloads: bool = False
    use_personal_profile: bool = False

    def verify(self) -> None:
        if self.mode != 'NETZ_QA_LOCAL_FIXTURE':
            raise ValueError('Only isolated fixture QA is available')
        if any((self.network_access, self.submit_forms, self.credentials,
                self.downloads, self.use_personal_profile)):
            raise ValueError('QA harness refuses network, credentials and effects')


async def run_local_dynamic_probe(*, policy: ProbePolicy | None = None,
                                  chromium_path: str | None = None) -> dict[str, Any]:
    """Run one *trusted, built-in* interactive JS page without any network or disk profile.

    No arbitrary user/page HTML or URLs are accepted; this is not browser-use.
    A fresh Chromium nonpersistent context is disposed after the evidence check.
    """
    (policy or ProbePolicy()).verify()
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        return {'status': 'UNAVAILABLE', 'reason': 'Playwright missing',
                'scope': 'QA_ONLY', 'browser_launched': False}
    async with async_playwright() as p:
        from pathlib import Path
        binary = (chromium_path or (p.chromium.executable_path if Path(p.chromium.executable_path).is_file() else None)
                  or shutil.which("chromium") or shutil.which("chromium-browser"))
        if not binary or not Path(binary).is_absolute() or not Path(binary).is_file():
            return {'status': 'UNAVAILABLE', 'reason': 'Dedicated Chromium missing',
                    'scope': 'QA_ONLY', 'browser_launched': False}
        browser = await p.chromium.launch(
            executable_path=str(binary), headless=True, chromium_sandbox=True,
            args=['--disable-background-networking', '--disable-extensions',
                  '--disable-sync', '--no-first-run'], timeout=15000)
        try:
            context = await browser.new_context(
                java_script_enabled=True, offline=True, accept_downloads=False,
                service_workers='block', permissions=[],
                viewport={'width': 960, 'height': 680})
            intercepted: list[str] = []

            async def reject_all(route):
                intercepted.append(route.request.url)
                await route.abort('blockedbyclient')

            await context.route('**/*', reject_all)
            page = await context.new_page()
            await page.set_content(PROOF_HTML, wait_until='domcontentloaded', timeout=10000)
            await page.locator('#probe').click(timeout=5000)
            await page.wait_for_function('window.probeNetworkDenied === true', timeout=5000)
            text = await page.locator('#result').inner_text()
            clicks = await page.evaluate('window.probeCount')
            cookies = await context.cookies()
            origins = (await context.storage_state()).get('origins', [])
            dom_hash = hashlib.sha256((await page.content()).encode('utf-8')).hexdigest()
            shot_hash = hashlib.sha256(await page.screenshot(timeout=10000)).hexdigest()
            passed = (text == 'פעיל: 1' and clicks == 1 and not cookies and not origins
                      and await page.evaluate('window.probeNetworkDenied') is True)
            result = {
                'status': 'PASS' if passed else 'FAIL', 'scope': 'QA_ONLY',
                'mode': 'NETZ_QA_LOCAL_FIXTURE', 'browser_launched': True,
                'javascript_executed': clicks == 1,
                'network_blocked': True,
                'external_requests_intercepted': len(intercepted),
                'credentials_used': False, 'personal_profile_used': False,
                'cookies_count': len(cookies), 'storage_origins_count': len(origins),
                'dom_sha256': dom_hash, 'screenshot_sha256': shot_hash,
                'public_website_supported': False, 'forms_submission_supported': False,
            }
            await context.close()
            return result
        finally:
            await browser.close()
