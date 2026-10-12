"""Netz's OPTIONAL future live-browser policy. NO OS/browser execution here.

This is a *request-validation library*, not a production live browser. A future
Playwright adapter must bind an ephemeral context to a pinned SourceFetcher and
fulfil allowed requests itself, while never calling route.continue_/fetch.
The historical browser.py static, offline mode remains the only active mode.
"""
from __future__ import annotations

from dataclasses import dataclass
import ipaddress
import re
from urllib.parse import urlsplit, parse_qsl, unquote

DANGEROUS = re.compile(r"(?:^|[/_.\-])(payment|checkout|purchase|upload|delete|logout|login|oauth|authorize|account|password|token|private|admin|send|publish|destroy|פרסום|מחיקה|תשלום|העלאה)(?:$|[/_.\-])", re.I)
SECRET_QUERY = frozenset({'api_key','apikey','access_token','refresh_token','token','secret','authorization','password','code'})
RESOURCES = frozenset({'document', 'stylesheet', 'script', 'image', 'font', 'xhr', 'fetch'})
SAFE_MIMES = frozenset({'text/html','text/plain','text/css','application/javascript','text/javascript','application/json',
                        'image/png','image/jpeg','image/webp','image/svg+xml','font/woff2'})


@dataclass(frozen=True)
class OwnerBrowserGrant:
    host: str
    source_id: str
    scope: str
    expiry: int
    verified: bool
    login_allowed: bool = False
    submit_allowed: bool = False
    personal_profile: bool = False
    use_cdp: bool = False
    external_payments: bool = False


def _public_host(name: str) -> bool:
    if not name or name.startswith(('-', '.')) or name.endswith(('-', '.')):
        return False
    if '.' not in name or name.endswith(('.local','.localhost','.internal','.test')):
        return False
    if not re.fullmatch(r'[a-z0-9.-]{3,253}', name):
        return False
    if '..' in name:
        return False
    try:
        ipaddress.ip_address(name)
        return False
    except ValueError:
        return True


def is_allowed_request(url: str, method: str, resource_type: str, grant: OwnerBrowserGrant, *, now: int) -> bool:
    """Only READ-ONLY public same-origin URLs; no credentials, writes, profiles.

    This must run *before* any network request and again on every redirect. It
    cannot itself pin DNS; the SourceFetcher must enforce TLS/public-IP pinning.
    """
    if not isinstance(grant, OwnerBrowserGrant) or not grant.verified or grant.scope != 'public_js_preview':
        return False
    if any((grant.login_allowed, grant.submit_allowed, grant.personal_profile, grant.use_cdp,
            grant.external_payments)):
        return False
    if type(now) is not int or grant.expiry <= now or grant.expiry > now + 900:
        return False
    if not isinstance(url, str) or len(url) > 2048 or not isinstance(method, str):
        return False
    if method.upper() not in {'GET', 'HEAD'} or method != method.upper():
        return False
    if resource_type not in RESOURCES:
        return False
    try:
        p = urlsplit(url)
    except ValueError:
        return False
    host = (p.hostname or '').lower()
    if p.scheme != 'https' or p.username is not None or p.password is not None or p.port not in (None, 443):
        return False
    if not _public_host(host) or host != grant.host.lower().rstrip('.'):
        return False
    if p.fragment:
        return False
    if DANGEROUS.search(unquote(p.path)) or '\\' in unquote(p.path):
        return False
    try:
        query = parse_qsl(p.query, keep_blank_values=True, strict_parsing=False, max_num_fields=80)
    except ValueError:
        return False
    for key, value in query:
        if key.lower().replace('-','_') in SECRET_QUERY or DANGEROUS.search(unquote(key)) or '\x00' in value:
            return False
    return True


def safe_fulfil_status(status: int, content_type: str, body_length: int) -> bool:
    """Reject redirects and large/unsafe bodies, no browser-side redirect bypass."""
    if type(status) is not int or status != 200:
        return False
    if type(body_length) is not int or not 0 <= body_length <= 2_000_000:
        return False
    if not isinstance(content_type,str):
        return False
    return content_type.split(';',1)[0].strip().lower() in SAFE_MIMES


def browser_isolation_contract(*, personal_profile: bool, remote_debugging_port: bool,
                               chromium_sandbox: bool, offline: bool, service_workers: str,
                               downloads: bool, owned_ephemeral_dir: bool, playwright_route: bool) -> bool:
    return (not personal_profile and not remote_debugging_port and chromium_sandbox and offline and
            service_workers == 'block' and not downloads and owned_ephemeral_dir and playwright_route)
