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
# GET alone is not proof of a side-effect-free endpoint. Only benign public
# document/search parameters can pass until a signed owner scope is implemented.
SAFE_QUERY = frozenset({'page','lang','q','search','sort','filter','limit','offset','view'})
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
    if not isinstance(grant, OwnerBrowserGrant) or grant.verified is not True or grant.scope != 'public_js_preview':
        return False
    if any(type(flag) is not bool or flag for flag in (
            grant.login_allowed, grant.submit_allowed, grant.personal_profile,
            grant.use_cdp, grant.external_payments)):
        return False
    if (type(now) is not int or type(grant.expiry) is not int
            or not now < grant.expiry <= now + 900):
        return False
    if (not isinstance(grant.host, str) or not _public_host(grant.host)
            or not isinstance(grant.source_id, str) or not grant.source_id.strip()):
        return False
    if (not isinstance(url, str) or not 0 < len(url) <= 2048
            or any(ord(ch) < 32 or ord(ch) == 127 for ch in url)
            or not isinstance(method, str) or not isinstance(resource_type, str)):
        return False
    if method.upper() not in {'GET', 'HEAD'} or method != method.upper():
        return False
    if resource_type not in RESOURCES:
        return False
    try:
        p = urlsplit(url)
    except ValueError:
        return False
    try:
        host = (p.hostname or '').lower()
        port = p.port
        username, password = p.username, p.password
    except (TypeError, ValueError):
        return False
    if p.scheme != 'https' or username is not None or password is not None or port not in (None, 443):
        return False
    if not _public_host(host) or host != grant.host.lower().rstrip('.'):
        return False
    if p.fragment:
        return False
    # Decode nested percent-escapes before inspection: browsers, proxies and
    # sites may normalize encoded paths more than once. Ambiguity fails closed.
    def normalized(part):
        try:
            for _ in range(3):
                decoded = unquote(part, errors='strict')
                if decoded == part:
                    break
                part = decoded
        except (ValueError, UnicodeError):
            return None
        return None if '%' in part else part
    path = normalized(p.path)
    if path is None or DANGEROUS.search(path) or '\\' in path:
        return False
    if any(part in {'.', '..'} for part in path.split('/')):
        return False
    try:
        query = parse_qsl(p.query, keep_blank_values=True, strict_parsing=True, max_num_fields=32)
    except ValueError:
        return False
    for key, value in query:
        key, value = normalized(key), normalized(value)
        if key is None or value is None:
            return False
        normal_key = key.lower().replace('-', '_')
        if (normal_key in SECRET_QUERY or normal_key not in SAFE_QUERY
                or DANGEROUS.search(key) or DANGEROUS.search(value)
                or '://' in value or '\\' in value
                or any(ord(ch) < 32 or ord(ch) == 127 for ch in value)):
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
