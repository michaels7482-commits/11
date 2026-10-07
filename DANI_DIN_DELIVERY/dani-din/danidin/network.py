"""Bounded read-only source retrieval; HTTPS sockets are pinned to public DNS answers.

No environment proxy, cloud API, model output, or arbitrary network client is used.
Fixture documents are explicitly local and never perform network access.
"""
from __future__ import annotations

import http.client
import hashlib
import ipaddress
import mimetypes
import os
import queue
import socket
import ssl
import stat
import threading
import time
import urllib.parse
import urllib.robotparser
from html.parser import HTMLParser
from pathlib import Path

from .policy import PolicyError, canonical_url, safe_path, check_source_authority
from .secrets import redact

USER_AGENT = "DaniDin/1.0 (local read-only research)"
_TEXT_TYPES = {"text/html", "text/plain", "text/markdown", "application/xhtml+xml", "application/json"}
_DNS_SLOTS = threading.BoundedSemaphore(4)


def _public_addresses(host: str, timeout: float = 5) -> list[str]:
    """Reject the entire DNS answer if even one address is not public."""
    deadline = time.monotonic() + timeout
    if not _DNS_SLOTS.acquire(timeout=max(0, timeout)):
        raise PolicyError("DNS resolver capacity unavailable")
    result = queue.Queue(maxsize=1)
    def resolve():
        try:
            result.put((socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM), None))
        except BaseException as exc:
            result.put((None, exc))
        finally:
            _DNS_SLOTS.release()
    # OS DNS calls cannot be cancelled. Daemon workers are bounded to four; a
    # hung resolver never stalls the caller or creates unbounded worker threads.
    threading.Thread(target=resolve, daemon=True, name="dani-dns").start()
    try:
        answers, error = result.get(timeout=max(0, deadline - time.monotonic()))
    except queue.Empty as exc:
        raise PolicyError("DNS resolution deadline exceeded") from exc
    if error is not None:
        raise PolicyError("DNS resolution failed") from error
    addresses = list(dict.fromkeys(answer[4][0] for answer in answers))
    if not addresses:
        raise PolicyError("DNS returned no addresses")
    for address in addresses:
        parsed = ipaddress.ip_address(address)
        if (not parsed.is_global or parsed.is_multicast or parsed.is_unspecified
                or parsed.is_reserved or parsed.is_loopback
                or (parsed.version == 6 and parsed.ipv4_mapped is not None)):
            raise PolicyError("DNS resolved to a non-public address")
    return addresses


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host: str, address: str, timeout: float):
        super().__init__(host, port=443, timeout=timeout, context=ssl.create_default_context())
        self.address = address
        self.deadline = time.monotonic() + timeout
        self.active_socket = None

    def connect(self):
        # Connecting to the literal address prevents a second DNS lookup/rebinding.
        raw = socket.create_connection((self.address, 443), timeout=self.timeout)
        try:
            remaining = self.deadline - time.monotonic()
            if remaining <= 0:
                raise PolicyError("HTTPS connection deadline exceeded")
            raw.settimeout(remaining)
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
            self.active_socket = self.sock
        except BaseException:
            raw.close()
            raise


def _validate_url(url: str, domain: str) -> str:
    original = urllib.parse.urlsplit(url)
    if original.username is not None or original.password is not None:
        raise PolicyError("URL credentials are forbidden")
    url = canonical_url(url)
    parsed = urllib.parse.urlsplit(url)
    host = parsed.hostname
    if parsed.scheme != "https" or not host:
        raise PolicyError("Only public HTTPS URLs are accepted")
    if any(key.lower().replace("-", "_") in {"api_key", "apikey", "access_token", "refresh_token", "token", "secret", "authorization", "password"} for key, value in urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)):
        raise PolicyError("Credentials in research query parameters are unsupported")
    if host in {"localhost", "localhost.localdomain"} or host.endswith((".localhost", ".local", ".internal")):
        raise PolicyError("Local/private hosts are forbidden")
    if not domain or host != domain.lower().rstrip("."):
        raise PolicyError("URL must remain on the exact allowlisted domain")
    return url


def _https_get(url: str, domain: str, maximum: int, timeout: float = 15) -> tuple[int, dict, bytes]:
    """One request, without redirects, on a certificate-verified pinned socket."""
    deadline = time.monotonic() + timeout
    url = _validate_url(url, domain)
    parsed = urllib.parse.urlsplit(url)
    address = _public_addresses(parsed.hostname, timeout=min(5, max(0, deadline - time.monotonic())))[0]
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise PolicyError("HTTPS retrieval deadline exceeded")
    connection = _PinnedHTTPSConnection(parsed.hostname, address, remaining)
    def expire():
        active = connection.active_socket
        if active is not None:
            try:
                active.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
    timer = threading.Timer(remaining, expire)
    timer.daemon = True
    timer.start()
    try:
        path = urllib.parse.urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
        connection.request("GET", path, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity", "Connection": "close"})
        response = connection.getresponse()
        headers = {key.lower(): value for key, value in response.getheaders()}
        encoding = headers.get("content-encoding", "identity").lower()
        if encoding not in {"", "identity"}:
            raise PolicyError("Compressed responses are unsupported; request identity encoding")
        length = headers.get("content-length")
        if length is not None:
            try:
                if int(length) < 0 or int(length) > maximum:
                    raise PolicyError("Response exceeds the source size limit")
            except ValueError as exc:
                raise PolicyError("Invalid Content-Length") from exc
        # A socket timeout alone can be extended by trickling bytes. Also enforce
        # a total read deadline and decrease the socket timeout before every read.
        chunks, total = [], 0
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise PolicyError("Response read deadline exceeded")
            if connection.sock is not None:
                connection.sock.settimeout(remaining)
            chunk = response.read1(min(65536, maximum + 1 - total))
            if not chunk:
                break
            total += len(chunk)
            if total > maximum:
                raise PolicyError("Response exceeds the source size limit")
            chunks.append(chunk)
        return response.status, headers, b"".join(chunks)
    except (OSError, ssl.SSLError, http.client.HTTPException) as exc:
        raise PolicyError("HTTPS retrieval failed: " + type(exc).__name__) from exc
    finally:
        timer.cancel()
        connection.close()


class _TextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.title_parts, self.hidden = [], [], 0
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript"}:
            self.hidden += 1
        if tag == "title":
            self.in_title = True
        if tag in {"p", "div", "br", "li", "h1", "h2", "h3", "tr"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript"} and self.hidden:
            self.hidden -= 1
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)
            if self.in_title:
                self.title_parts.append(data)


def _document(url: str, raw: bytes, content_type: str) -> dict:
    mime = content_type.split(";", 1)[0].strip().lower()
    if mime not in _TEXT_TYPES:
        raise PolicyError("Only textual research documents are supported")
    charset = "utf-8"
    for part in content_type.split(";")[1:]:
        if part.strip().lower().startswith("charset="):
            charset = part.split("=", 1)[1].strip(' "')
    try:
        decoded = raw.decode(charset, errors="replace")
    except LookupError as exc:
        raise PolicyError("Unsupported document character encoding") from exc
    title = urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1] or url
    if mime in {"text/html", "application/xhtml+xml"}:
        parser = _TextParser()
        parser.feed(decoded)
        text = "\n".join(" ".join(line.split()) for line in "".join(parser.parts).splitlines() if line.strip())
        title = " ".join("".join(parser.title_parts).split()) or title
    else:
        text = decoded
    return {"url": url, "title": title[:500], "text": text, "raw": raw, "content_type": content_type}


class SourceFetcher:
    def __init__(self, store, settings, policy):
        self.store, self.settings, self.policy = store, settings, policy
        self._lock = threading.RLock()
        self._next = {}
        self._robots = {}
        self._local = threading.local()

    def _budget(self):
        deadline = getattr(self._local, "deadline", None)
        remaining = 15 if deadline is None else deadline - time.monotonic()
        if remaining <= 0:
            raise PolicyError("Source fetch deadline exceeded")
        return remaining

    def _throttle(self, domain: str, delay: float = 1):
        if not self._lock.acquire(timeout=self._budget()):
            raise PolicyError("Source fetch deadline exceeded waiting for rate-limit lock")
        try:
            remaining = self._next.get(domain, 0) - time.monotonic()
            if remaining > 0:
                if remaining >= self._budget():
                    raise PolicyError("Source fetch deadline exceeded while rate limited")
                time.sleep(remaining)
            self._next[domain] = time.monotonic() + max(1, delay)
        finally:
            self._lock.release()

    def _request(self, url, domain, maximum, lease, subject, delay=1):
        for _ in range(4):
            self.policy.check(lease["id"], subject, "source.fetch", target=lease["source_id"])
            url = _validate_url(url, domain)
            self._throttle(domain, delay)
            status, headers, raw = _https_get(url, domain, maximum, timeout=min(15, self._budget()))
            if status in {301, 302, 303, 307, 308}:
                location = headers.get("location")
                if not location:
                    raise PolicyError("Redirect has no Location")
                url = _validate_url(urllib.parse.urljoin(url, location), domain)
                continue
            return url, status, headers, raw
        raise PolicyError("Too many redirects")

    def _robots_policy(self, domain, lease, subject):
        cached = self._robots.get(domain)
        if cached and cached[0] > time.monotonic():
            return cached[1:]
        url, status, headers, raw = self._request("https://" + domain + "/robots.txt", domain, min(self.settings.max_bytes, 128000), lease, subject)
        parser = urllib.robotparser.RobotFileParser(url)
        if status == 404:
            parser.parse(["User-agent: *", "Allow: /"])
        elif status == 200:
            parser.parse(raw.decode("utf-8", "replace").splitlines())
        else:
            raise PolicyError("Robots policy unavailable or denies access (HTTP " + str(status) + ")")
        delay = parser.crawl_delay("DaniDin") or parser.crawl_delay("*") or 1
        rate = parser.request_rate("DaniDin") or parser.request_rate("*")
        if rate and rate.requests > 0:
            delay = max(delay, rate.seconds / rate.requests)
        if delay > 60:
            raise PolicyError("Robots crawl delay exceeds this worker's bounded wait")
        self._robots[domain] = (time.monotonic() + 300, parser, delay)
        return parser, delay

    def fetch(self, source: dict, lease: dict, subject: str) -> dict:
        check_source_authority(self.store, source)
        previous = getattr(self._local, "deadline", None)
        self._local.deadline = time.monotonic() + self.settings.job_timeout
        trace_id = lease.get("id", "")
        self.store.event("NETWORK_FETCH_STARTED", {"source_id": source.get("id"), "url": redact(source.get("url", "")), "subject": subject}, trace_id)
        try:
            result = self._fetch(source, lease, subject)
            self.store.event("NETWORK_FETCH_COMPLETED", {"source_id": source.get("id"), "url": redact(result["url"]), "subject": subject, "bytes": len(result["raw"]), "sha256": hashlib.sha256(result["raw"]).hexdigest(), "content_type": result["content_type"]}, trace_id)
            return result
        except BaseException as exc:
            self.store.event("NETWORK_FETCH_REJECTED_OR_FAILED", {"source_id": source.get("id"), "subject": subject, "error_type": type(exc).__name__}, trace_id)
            raise
        finally:
            self._local.deadline = previous

    def _fetch(self, source: dict, lease: dict, subject: str) -> dict:
        self._budget()
        if not source.get("allowed"):
            raise PolicyError("Source is not allowlisted")
        source_id = source.get("id")
        if not source_id:
            raise PolicyError("Source requires a persisted identity")
        self.policy.check(lease["id"], subject, "source.fetch", target=source_id)
        lease = {**lease, "source_id": source_id}
        url = source["url"]
        if url.startswith("fixture://"):
            parsed = urllib.parse.urlsplit(url)
            basename = parsed.netloc
            if (not basename or basename in {".", ".."} or parsed.path or parsed.query or parsed.fragment
                    or "/" in basename or "\\" in basename or "%" in basename):
                raise PolicyError("Fixture URL requires a plain basename")
            path = safe_path(self.settings.fixtures_dir, basename)
            try:
                fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
                with os.fdopen(fd, "rb") as fixture:
                    if not stat.S_ISREG(os.fstat(fixture.fileno()).st_mode):
                        raise PolicyError("Fixture must be a regular file")
                    raw = fixture.read(self.settings.max_bytes + 1)
            except OSError as exc:
                raise PolicyError("Fixture cannot be read") from exc
            if len(raw) > self.settings.max_bytes:
                raise PolicyError("Fixture exceeds the source size limit")
            content_type = mimetypes.guess_type(basename)[0] or "text/plain"
        else:
            domain = source.get("domain", "")
            url = _validate_url(url, domain)
            robots, delay = self._robots_policy(domain, lease, subject)
            if not robots.can_fetch("DaniDin", url):
                raise PolicyError("robots.txt disallows this source")
            # Each redirected destination must satisfy robots as well as domain.
            for _ in range(4):
                self.policy.check(lease["id"], subject, "source.fetch", target=source_id)
                if not robots.can_fetch("DaniDin", url):
                    raise PolicyError("robots.txt disallows redirect destination")
                self._throttle(domain, delay)
                status, headers, raw = _https_get(url, domain, self.settings.max_bytes, timeout=min(15, self._budget()))
                if status in {301, 302, 303, 307, 308}:
                    location = headers.get("location")
                    if not location:
                        raise PolicyError("Redirect has no Location")
                    url = _validate_url(urllib.parse.urljoin(url, location), domain)
                    continue
                if status != 200:
                    raise PolicyError("Source returned HTTP " + str(status))
                content_type = headers.get("content-type", "")
                break
            else:
                raise PolicyError("Too many redirects")
        self.policy.check(lease["id"], subject, "source.fetch", target=source_id)
        self._budget()
        check_source_authority(self.store, source)
        result = _document(url, raw, content_type)
        self.store.execute("UPDATE sources SET last_fetch_at=? WHERE id=?", (time.time(), source_id))
        return result
