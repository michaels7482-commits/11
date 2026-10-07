"""Netz: real Chromium evidence of isolated, static research documents.

This deliberately does not impersonate a live-browser agent. HTTPS documents
are fetched through network.SourceFetcher's pinned TLS socket, sanitized, then
rendered offline with JavaScript disabled. Dynamic sites and authenticated
sessions are unsupported. Approved clicks follow native links through the same
fetcher; approved fills affect only this isolated document and cannot submit.
"""
from __future__ import annotations

import asyncio
import contextvars
import hashlib
import hmac
import html
import json
import os
import re
import shutil
import tempfile
import time
import urllib.parse
from contextlib import asynccontextmanager
from html.parser import HTMLParser
from pathlib import Path

from .network import SourceFetcher, _validate_url
from .policy import PolicyError
from .storage import canonical_json, uid

SCHEMA = """
CREATE TABLE IF NOT EXISTS browser_sessions(
 id TEXT PRIMARY KEY, source_id TEXT REFERENCES sources(id),principal TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('STARTING','RUNNING','COMPLETED','FAILED','CANCELLED','UNAVAILABLE')),
 mode TEXT NOT NULL,isolated INTEGER NOT NULL,downloads_dir TEXT NOT NULL,
 evidence_ids_json TEXT NOT NULL DEFAULT '[]',started_at REAL NOT NULL,finished_at REAL,error_type TEXT);
CREATE INDEX IF NOT EXISTS browser_sessions_started ON browser_sessions(started_at);
"""

_DENIED = re.compile(r"payment|checkout|purchase|credit.?card|password|delete|destroy|remove|submit|send|publish|upload|permission|authorize|oauth|sign.?in|log.?in|log.?out|unsubscribe|תשלום|רכישה|מחיק|מחק|שלח|פרסם|העלה", re.I)
_SAFE_TAGS = {"html", "head", "title", "body", "main", "article", "section", "header", "footer", "nav", "aside", "div", "span", "p", "br", "hr", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "li", "dl", "dt", "dd", "table", "thead", "tbody", "tfoot", "tr", "th", "td", "caption", "pre", "code", "blockquote", "strong", "em", "b", "i", "u", "small", "a", "label", "input", "textarea"}
_VOID = {"br", "hr", "input"}
_BLOCK_CONTENT = {"script", "style", "noscript", "iframe", "object", "embed", "svg", "math", "template"}
_ATTRS = {"id", "class", "title", "aria-label", "role", "name", "type", "value", "placeholder", "readonly", "disabled", "colspan", "rowspan", "dir", "lang"}
_FIELD_TYPES = {"text", "search", "email", "tel", "url"}


def _safe_destination(base: str, href: str, domain: str) -> str:
    href = html.unescape(href).strip()
    if not href or len(href) > 2048 or _DENIED.search(urllib.parse.unquote(href)):
        raise PolicyError("Unsafe or unsupported link destination")
    if base.startswith("fixture://"):
        if href.startswith("#"):
            raise PolicyError("Fragment-only clicks are unsupported")
        destination = href if href.startswith("fixture://") else "fixture://" + href
        parsed = urllib.parse.urlsplit(destination)
        if (parsed.scheme != "fixture" or not parsed.netloc or parsed.netloc in {".", ".."}
                or parsed.path or parsed.query or parsed.fragment or "%" in parsed.netloc or "\\" in parsed.netloc):
            raise PolicyError("Fixture link must be a plain fixture basename")
        return destination
    destination = urllib.parse.urljoin(base, href)
    if urllib.parse.urlsplit(destination).fragment:
        raise PolicyError("Fragment-only/dynamic clicks are unsupported")
    return _validate_url(destination, domain)


class _Sanitizer(HTMLParser):
    def __init__(self, url, domain):
        super().__init__(convert_charrefs=True)
        self.url, self.domain, self.output, self.blocked = url, domain, [], []

    def handle_starttag(self, tag, attrs):
        if self.blocked:
            if tag in _BLOCK_CONTENT:
                self.blocked.append(tag)
            return
        if tag in _BLOCK_CONTENT:
            self.blocked.append(tag)
            return
        if tag == "form":
            self.output.append('<section data-dani-form="true">')
            return
        if tag not in _SAFE_TAGS:
            return
        allowed = []
        for key, value in attrs:
            value = value or ""
            if key in _ATTRS:
                allowed.append((key, value[:2000]))
            elif tag == "a" and key == "href":
                try:
                    allowed.append((key, _safe_destination(self.url, value, self.domain)))
                except PolicyError:
                    allowed.append(("data-dani-blocked", "true"))
        if tag == "input":
            field_type = (dict(attrs).get("type") or "text").lower()
            if field_type not in _FIELD_TYPES:
                return
            allowed.extend([("autocomplete", "off")])
        rendered = "".join(' ' + key + '="' + html.escape(value, quote=True) + '"' for key, value in allowed)
        self.output.append("<" + tag + rendered + ">")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in _VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if self.blocked:
            if tag == self.blocked[-1]:
                self.blocked.pop()
            return
        if tag == "form":
            self.output.append("</section>")
        elif tag in _SAFE_TAGS and tag not in _VOID:
            self.output.append("</" + tag + ">")

    def handle_data(self, text):
        if not self.blocked:
            self.output.append(html.escape(text))


def sanitized_document(document: dict, domain: str) -> str:
    mime = document["content_type"].split(";", 1)[0].lower()
    if mime in {"text/html", "application/xhtml+xml"}:
        charset = "utf-8"
        for part in document["content_type"].split(";")[1:]:
            if part.strip().lower().startswith("charset="):
                charset = part.split("=", 1)[1].strip(' "')
        parser = _Sanitizer(document["url"], domain)
        parser.feed(document["raw"].decode(charset, "replace"))
        body = "".join(parser.output)
    else:
        body = "<pre>" + html.escape(document["text"]) + "</pre>"
    # No imported resources, original CSS, executable markup, or form actions.
    return ('<!doctype html><html><head><meta charset="utf-8">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; form-action \'none\'; base-uri \'none\'">'
            '<title>' + html.escape(document["title"]) + '</title>'
            '<style>body{font:17px system-ui,sans-serif;max-width:1100px;margin:32px auto;padding:20px;color:#17202a;background:#fff}pre{white-space:pre-wrap}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:7px}a{color:#1748a5}input,textarea{padding:8px;border:1px solid #aaa}</style>'
            '</head><body><aside style="background:#eef3fa;padding:12px">Netz · static, offline document · ' + html.escape(document["url"]) + '</aside>' + body + '</body></html>')


def _validate_action(action):
    action = action or {"type": "navigate"}
    if isinstance(action, dict) and action.get("type") in {"login", "password", "2fa", "captcha", "payment", "identity", "selfie"}:
        raise PolicyError("This action requires an owner-managed Human Gate and is unsupported by the static browser adapter")
    if not isinstance(action, dict) or action.get("type") not in {"navigate", "click", "fill"}:
        raise PolicyError("Only static navigation, native link follow, and isolated text fill are supported")
    allowed = {"type"} if action["type"] == "navigate" else {"type", "selector"} | ({"value"} if action["type"] == "fill" else set())
    if set(action) - allowed:
        raise PolicyError("Unexpected browser action fields")
    if action["type"] != "navigate":
        selector = action.get("selector", "")
        if not isinstance(selector, str) or not selector or len(selector) > 200 or ">>" in selector or "=" == selector[:1] or re.search(r"(?:^|\s)(?:xpath|text|js|id|data-testid)=", selector):
            raise PolicyError("Provide one bounded CSS selector")
    if action["type"] == "fill" and (not isinstance(action.get("value"), str) or len(action["value"]) > 1000):
        raise PolicyError("Fill requires at most 1000 characters of text")
    return dict(action)


class _Unavailable(Exception):
    pass


def chromium_executable(playwright=None):
    """Resolve an owner-selected absolute executable without shell evaluation.

    An invalid explicit configuration never falls back to a different browser.
    No user browser profile or running Chrome debugging endpoint is consulted.
    """
    configured = os.environ.get("DANI_CHROMIUM_EXECUTABLE")
    if configured is not None:
        path = Path(configured)
        return str(path) if path.is_absolute() and path.is_file() else None
    if playwright is not None:
        path = Path(playwright.chromium.executable_path)
        if path.is_file():
            return str(path)
    system = shutil.which("chromium") or shutil.which("chromium-browser") or shutil.which("google-chrome")
    if system or playwright is not None:
        return system
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as installed:
            return chromium_executable(installed)
    except (ImportError, RuntimeError):
        return None


class Netz:
    def __init__(self, store, settings, policy):
        self.store, self.settings, self.policy = store, settings, policy
        self.fetcher = SourceFetcher(store, settings, policy)
        self._tasks = {}
        self._downloads = contextvars.ContextVar("netz_downloads_" + uid(), default=None)

    def _tracking_enabled(self):
        return self.store.one("SELECT name FROM sqlite_master WHERE type='table' AND name='browser_sessions'") is not None

    def sessions(self, limit=50):
        if type(limit) is not int or not 1 <= limit <= 100:
            raise PolicyError("Browser session limit must be 1..100")
        return self.store.all("SELECT * FROM browser_sessions ORDER BY started_at DESC LIMIT ?", (limit,)) if self._tracking_enabled() else []

    def cancel(self, session_id):
        if not self._tracking_enabled():
            raise PolicyError("Browser session tracking is unavailable")
        changed = self.store.execute("UPDATE browser_sessions SET state='CANCELLED',finished_at=? WHERE id=? AND state IN ('STARTING','RUNNING')", (time.time(), session_id))
        if not changed:
            raise PolicyError("Browser session is absent or already terminal")
        task = self._tasks.get(session_id)
        if task is not None:
            task.cancel()
        self.store.event("BROWSER_SESSION_CANCELLED", {"session_id": session_id})
        return {"session_id": session_id, "state": "CANCELLED", "network_calls": "A pending pinned source fetch remains bounded by its deadline; its lease is revoked during cancellation cleanup"}

    async def _tracked(self, source_id, operation, invoke):
        if not self._tracking_enabled():
            return await invoke()
        identity = uid()
        root = self.settings.data_dir / "browser_sessions"
        if root.is_symlink():
            raise PolicyError("Browser session directory must not be a symlink")
        downloads = root / identity / "downloads"
        downloads.mkdir(parents=True, mode=0o700)
        if os.name != "nt":
            root.chmod(0o700)
            downloads.parent.chmod(0o700)
            downloads.chmod(0o700)
        self.store.execute("INSERT INTO browser_sessions(id,source_id,principal,state,mode,isolated,downloads_dir,started_at) VALUES (?,?,?,?,?,?,?,?)", (identity, source_id, "netz", "STARTING", "static_document", 1, str(downloads), time.time()))
        self.store.event("BROWSER_SESSION_STARTED", {"session_id": identity, "source_id": source_id, "operation": operation, "mode": "static_document", "isolated": True, "downloads_enabled": False})
        token = self._downloads.set(str(downloads))
        self._tasks[identity] = asyncio.current_task()
        try:
            self.store.execute("UPDATE browser_sessions SET state='RUNNING' WHERE id=? AND state='STARTING'", (identity,))
            result = await invoke()
            state = "COMPLETED" if result.get("available") else "UNAVAILABLE"
            evidence_ids = [entry["id"] for entry in result.get("evidence", [])]
            self.store.execute("UPDATE browser_sessions SET state=?,evidence_ids_json=?,finished_at=? WHERE id=? AND state='RUNNING'", (state, canonical_json(evidence_ids), time.time(), identity))
            self.store.event("BROWSER_SESSION_FINISHED", {"session_id": identity, "state": state, "evidence_ids": evidence_ids})
            return {**result, "session_id": identity, "isolated": True, "downloads_enabled": False}
        except BaseException as exc:
            state = "CANCELLED" if isinstance(exc, asyncio.CancelledError) else "FAILED"
            self.store.execute("UPDATE browser_sessions SET state=?,finished_at=?,error_type=? WHERE id=? AND state IN ('STARTING','RUNNING')", (state, time.time(), type(exc).__name__, identity))
            self.store.event("BROWSER_SESSION_FINISHED", {"session_id": identity, "state": state, "error_type": type(exc).__name__})
            raise
        finally:
            self._downloads.reset(token)
            self._tasks.pop(identity, None)

    def _source(self, source_id):
        source = self.store.one("SELECT * FROM sources WHERE id=?", (source_id,))
        if not source or not source.get("allowed"):
            raise PolicyError("Browser source is missing or not allowlisted")
        if _DENIED.search(urllib.parse.unquote(source["url"])):
            raise PolicyError("Sensitive/action destinations are unsupported")
        return source

    @asynccontextmanager
    async def _session(self):
        try:
            from playwright.async_api import async_playwright
        except ImportError as exc:
            raise _Unavailable("Playwright is not installed") from exc
        async with async_playwright() as playwright:
            executable = chromium_executable(playwright)
            if not executable:
                raise _Unavailable("Chromium is unavailable; install verified browser dependencies or configure DANI_CHROMIUM_EXECUTABLE as an existing absolute path")
            try:
                browser = await playwright.chromium.launch(executable_path=executable, headless=not self.settings.headed, chromium_sandbox=True, timeout=15000, downloads_path=self._downloads.get())
            except Exception as exc:
                raise _Unavailable("Chromium could not start: " + str(exc).splitlines()[0][:240]) from exc
            try:
                context = await browser.new_context(java_script_enabled=False, service_workers="block", offline=True, accept_downloads=False, viewport={"width": 1280, "height": 900})
                async def reject_network(route):
                    await route.abort("blockedbyclient")
                await context.route("**/*", reject_network)
                await context.tracing.start(screenshots=True, snapshots=True, sources=False)
                page = await context.new_page()
                page.set_default_timeout(5000)
                yield context, page
            finally:
                await browser.close()

    async def _render(self, page, document, source):
        await page.set_content(sanitized_document(document, source.get("domain", "")), wait_until="domcontentloaded", timeout=10000)
        content = await page.content()
        return hashlib.sha256(content.encode()).hexdigest()

    async def _descriptor(self, page, action, source, document):
        locator = page.locator(action["selector"])
        if await locator.count() != 1 or not await locator.is_visible() or not await locator.is_enabled():
            raise PolicyError("Selector must identify exactly one visible, enabled element")
        descriptor = await locator.evaluate("element => ({tag:element.tagName.toLowerCase(),type:element.getAttribute('type')||'text',href:element.getAttribute('href')||'',text:element.textContent.trim().slice(0,200),label:element.getAttribute('aria-label')||'',name:element.getAttribute('name')||'',id:element.id,placeholder:element.getAttribute('placeholder')||'',readonly:element.hasAttribute('readonly'),in_form:!!element.closest('[data-dani-form]'),blocked:element.hasAttribute('data-dani-blocked')})")
        if _DENIED.search(" ".join(str(value) for value in descriptor.values())):
            raise PolicyError("Sensitive/destructive elements are permanently unsupported")
        if action["type"] == "click":
            if descriptor["tag"] != "a" or descriptor["in_form"] or descriptor["blocked"]:
                raise PolicyError("Only native, non-form, same-domain links can be followed")
            descriptor["destination"] = _safe_destination(document["url"], descriptor["href"], source.get("domain", ""))
        else:
            if descriptor["tag"] not in {"input", "textarea"} or descriptor["type"] not in _FIELD_TYPES or descriptor["in_form"] or descriptor["readonly"]:
                raise PolicyError("Only non-form ordinary text fields can be filled; submission is unsupported")
        return descriptor

    async def _evidence(self, context, page, trace_id, metadata):
        metadata = {**metadata, "browser_version": context.browser.version, "capture": "viewport"}
        dom = await page.content()
        dom_evidence = self.store.put_evidence(dom.encode(), "browser.dom", trace_id, metadata, suffix=".html")
        screenshot = await page.screenshot(full_page=False, timeout=10000)
        screenshot_evidence = self.store.put_evidence(screenshot, "browser.screenshot", trace_id, metadata, suffix=".png")
        with tempfile.TemporaryDirectory(dir=self.settings.evidence_dir) as directory:
            trace_path = Path(directory) / "trace.zip"
            await context.tracing.stop(path=str(trace_path))
            trace_evidence = self.store.put_evidence(trace_path.read_bytes(), "browser.trace", trace_id, metadata, suffix=".zip")
        return [dom_evidence, screenshot_evidence, trace_evidence]

    def _lease(self, source):
        domain = "fixture" if source["url"].startswith("fixture://") else source["domain"]
        lease = self.policy.grant("netz", ["source.fetch", "browser.navigate", "browser.interact"], {"source_ids": [source["id"]], "domains": [domain]}, ttl=120)
        return lease, domain

    @staticmethod
    def _unavailable(reason):
        return {"available": False, "capability": "UNAVAILABLE", "mode": "static_document", "reason": reason, "evidence": []}

    def _preview_signature(self, preview):
        body = {key: value for key, value in preview.items() if key != "signature"}
        key = self.settings.secret_path.read_bytes().strip()
        return hmac.new(key, canonical_json(body).encode(), hashlib.sha256).hexdigest()

    async def dry_run(self, source_id: str, action: dict | None = None) -> dict:
        action = _validate_action(action)
        self._source(source_id)
        return await self._tracked(source_id, "preview", lambda: self._dry_run(source_id, action))

    async def _dry_run(self, source_id: str, action: dict | None = None) -> dict:
        action = _validate_action(action)
        source = self._source(source_id)
        lease, domain = self._lease(source)
        trace_id = uid()
        retain_lease = False
        try:
            async with self._session() as (context, page):
                self.policy.check(lease["id"], "netz", "browser.navigate", target=domain)
                document = await asyncio.to_thread(self.fetcher.fetch, source, lease, "netz")
                dom_hash = await self._render(page, document, source)
                preview = None
                if action["type"] != "navigate":
                    descriptor = await self._descriptor(page, action, source, document)
                    preview = {"source_id": source_id, "source_url": source["url"], "source_domain": source["domain"], "url": document["url"], "action": action, "descriptor": descriptor, "dom_hash": dom_hash, "source_sha256": hashlib.sha256(document["raw"]).hexdigest(), "lease_id": lease["id"], "domain": domain, "mode": "static_document", "warning": "Static offline document. Native links use bounded source retrieval; text fills cannot submit. Live JavaScript, authentication, payments and publishing are unsupported."}
                    preview["signature"] = self._preview_signature(preview)
                evidence = await self._evidence(context, page, trace_id, {"mode": "static_document", "source_id": source_id, "url": document["url"], "dom_hash": dom_hash, "phase": "preview"})
                result = {"available": True, "mode": "static_document", "url": document["url"], "dom_hash": dom_hash, "evidence": evidence, "requires_approval": preview is not None}
                if preview:
                    approval_id, created = uid(), time.time()
                    expires = min(created + 120, lease["expires_at"])
                    self.store.execute("INSERT INTO approvals (id,action_type,preview_json,status,created_at,expires_at) VALUES (?,?,?,?,?,?)", (approval_id, "browser." + action["type"], canonical_json(preview), "PENDING", created, expires))
                    retain_lease = True
                    result.update({"approval_id": approval_id, "preview": preview, "expires_at": expires})
                self.store.event("browser.preview", {"source_id": source_id, "action": action["type"], "mode": "static_document", "approval_id": result.get("approval_id")}, trace_id)
                return result
        except _Unavailable as exc:
            return self._unavailable(str(exc))
        finally:
            if not retain_lease:
                self.policy.revoke(lease["id"])

    async def execute(self, approval_id: str) -> dict:
        row = self.store.one("SELECT preview_json FROM approvals WHERE id=? AND action_type IN ('browser.click','browser.fill')", (approval_id,))
        try:
            source_id = json.loads(row["preview_json"]).get("source_id") if row else None
        except (ValueError, TypeError):
            source_id = None
        return await self._tracked(source_id, "execute", lambda: self._execute(approval_id))

    async def _execute(self, approval_id: str) -> dict:
        with self.store.connect() as connection:
            cursor = connection.execute("UPDATE approvals SET status='EXECUTING' WHERE id=? AND status='APPROVED' AND expires_at>? AND action_type IN ('browser.click','browser.fill')", (approval_id, time.time()))
            if cursor.rowcount != 1:
                raise PolicyError("Browser action requires an unexpired, unused explicit approval")
        approval = self.store.one("SELECT * FROM approvals WHERE id=?", (approval_id,))
        preview = {}
        trace_id = uid()
        try:
            try:
                preview = json.loads(approval["preview_json"])
            except (ValueError, TypeError) as exc:
                raise PolicyError("Browser approval preview is invalid") from exc
            if not isinstance(preview, dict) or not isinstance(preview.get("signature"), str) or not hmac.compare_digest(preview["signature"], self._preview_signature(preview)):
                raise PolicyError("Browser approval preview integrity check failed")
            action = _validate_action(preview["action"])
            source = self._source(preview["source_id"])
            if source["url"] != preview["source_url"] or source["domain"] != preview["source_domain"]:
                raise PolicyError("Source changed after preview; create a new preview")
            lease = {"id": preview["lease_id"]}
            self.policy.check(lease["id"], "netz", "browser.interact", target=preview["domain"])
            async with self._session() as (context, page):
                document = await asyncio.to_thread(self.fetcher.fetch, source, lease, "netz")
                dom_hash = await self._render(page, document, source)
                if dom_hash != preview["dom_hash"] or hashlib.sha256(document["raw"]).hexdigest() != preview["source_sha256"]:
                    raise PolicyError("Document/DOM changed after preview; create a new preview")
                descriptor = await self._descriptor(page, action, source, document)
                if canonical_json(descriptor) != canonical_json(preview["descriptor"]):
                    raise PolicyError("Element changed after preview")
                self.policy.check(lease["id"], "netz", "browser.interact", target=preview["domain"])
                current = self.store.one("SELECT status,expires_at FROM approvals WHERE id=?", (approval_id,))
                if current["status"] != "EXECUTING" or current["expires_at"] <= time.time():
                    raise PolicyError("Approval expired during verification")
                if action["type"] == "click":
                    destination = descriptor["destination"]
                    next_document = await asyncio.to_thread(self.fetcher.fetch, {**source, "url": destination}, lease, "netz")
                    dom_hash = await self._render(page, next_document, source)
                    result_url, operation = next_document["url"], "approved_native_link_follow"
                else:
                    await page.locator(action["selector"]).fill(action["value"])
                    result_url, operation = document["url"], "isolated_document_text_fill"
                evidence = await self._evidence(context, page, trace_id, {"mode": "static_document", "source_id": source["id"], "url": result_url, "dom_hash": dom_hash, "phase": "executed", "approval_id": approval_id, "operation": operation})
                self.store.execute("UPDATE approvals SET status='EXECUTED' WHERE id=? AND status='EXECUTING'", (approval_id,))
                self.store.event("browser.executed", {"approval_id": approval_id, "operation": operation, "mode": "static_document", "url": result_url}, trace_id)
                return {"available": True, "mode": "static_document", "operation": operation, "url": result_url, "evidence": evidence, "approval_id": approval_id}
        except _Unavailable as exc:
            self.store.execute("UPDATE approvals SET status='FAILED' WHERE id=?", (approval_id,))
            return self._unavailable(str(exc))
        except BaseException:
            self.store.execute("UPDATE approvals SET status='FAILED' WHERE id=?", (approval_id,))
            raise
        finally:
            if isinstance(preview, dict) and "lease_id" in preview:
                self.policy.revoke(preview["lease_id"])
