"""Native local adapters guarded by both permissions and signed capabilities.

The bundled file/process implementation is independent of an external Desktop
Commander installation. Commands are constrained and previewed; the owner must
approve them. Executed tests still run project code with the owner's OS rights,
so an approval never claims to provide an operating-system sandbox.
"""
from __future__ import annotations

import asyncio
import hashlib
import http.client
import importlib.util
import json
import re
import shutil
import sys
import socket
import threading
import time
import urllib.parse
from pathlib import Path

from .policy import PolicyError
from .secrets import redact
from .storage import canonical_json, uid

SCHEMA = """
CREATE TABLE IF NOT EXISTS capability_registry(
 id TEXT PRIMARY KEY,name TEXT UNIQUE NOT NULL,adapter TEXT NOT NULL,status TEXT NOT NULL
 CHECK(status IN ('UP','DOWN','UNCONFIGURED','OPTIONAL')),details_json TEXT NOT NULL,checked_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS native_approvals(
 approval_id TEXT PRIMARY KEY REFERENCES approvals(id),tool TEXT NOT NULL,principal TEXT NOT NULL,
 capability TEXT NOT NULL,resource TEXT NOT NULL,params_sha256 TEXT NOT NULL,created_at REAL NOT NULL);
"""


class NativeTools:
    def __init__(self, store, settings, commander, policy, permissions, browser=None):
        self.store, self.settings, self.commander = store, settings, commander
        self.policy, self.permissions = policy, permissions
        self.browser = browser

    def registry(self):
        try:
            playwright = importlib.util.find_spec("playwright") is not None
        except (ImportError, ValueError):
            playwright = False
        installed_chromium = shutil.which("chromium") or shutil.which("chromium-browser") or shutil.which("google-chrome")
        entries = [
            ("filesystem", "native.files", "UP" if self.commander.root.is_dir() else "DOWN", {"workspace": str(self.commander.root), "guarded": True}),
            ("process", "native.constrained_process", "UP" if Path(sys.executable).is_file() else "DOWN", {"requires_owner_approval": True, "shell": False, "os_sandbox": False, "allowed": ["git read commands", "Python unittest"]}),
            ("git", "native.git", "UP" if shutil.which("git") else "UNCONFIGURED", {"installed": bool(shutil.which("git")), "read_only_commands": ["status", "log", "diff"], "requires_owner_approval": True}),
            ("tests", "native.unittest", "UP" if Path(sys.executable).is_file() else "DOWN", {"runner": "stdlib unittest", "requires_owner_approval": True, "executes_project_code": True}),
            ("local_http", "native.loopback_http", "UP", {"methods": ["GET"], "scope": "explicitly selected numeric loopback endpoint", "redirects": False, "health_probed": False}),
            ("browser", "netz.playwright_static", "OPTIONAL", {"playwright_installed": playwright, "system_chromium_found": bool(installed_chromium), "launch_verified": False, "mode": "static_document", "personal_profiles": False}),
            ("model", "universal_model_exchange", "OPTIONAL", {"endpoints_configured": True, "health_probed": False, "models_downloaded_automatically": False}),
            ("desktop_commander", "external.optional_adapter", "UNCONFIGURED", {"required_for_boot": False, "connected": False}),
        ]
        rows = []
        for name, adapter, status, details in entries:
            row = {"id": name, "name": name, "adapter": adapter, "status": status, "details": details, "checked_at": time.time()}
            self.store.execute("INSERT INTO capability_registry (id,name,adapter,status,details_json,checked_at) VALUES (?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,adapter=excluded.adapter,status=excluded.status,details_json=excluded.details_json,checked_at=excluded.checked_at", (name, name, adapter, status, canonical_json(details), row["checked_at"]))
            rows.append(row)
        return {"workspace": str(self.commander.root), "tools": rows, "external_desktop_commander_required": False}

    def _authorize(self, lease_id, principal, capability, resource):
        # Neither a permission nor a lease can replace the other.
        self.policy.check(lease_id, principal, capability, target=resource)
        self.permissions.check(principal, capability, resource=resource)

    def _workspace_resource(self, relative="."):
        _, relative = self.commander._path(relative, root_allowed=True)
        return "workspace:" + (relative or ".")

    def _params(self, params, fields):
        if not isinstance(params, dict) or set(params) - set(fields):
            raise PolicyError("Unexpected native tool parameters")
        return params

    def _git(self, name, params):
        self._params(params, {"cwd", "limit", "paths"})
        cwd = params.get("cwd", ".")
        self.commander._path(cwd, root_allowed=True)
        argv = ["git", "--no-pager", "--no-optional-locks", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=", "-c", "diff.external="]
        if name == "git.status":
            if set(params) - {"cwd"}:
                raise PolicyError("Status does not accept command options")
            argv += ["status", "--short", "--untracked-files=no"]
        elif name == "git.log":
            if set(params) - {"cwd", "limit"}:
                raise PolicyError("Log does not accept command options")
            limit = params.get("limit", 10)
            if type(limit) is not int or not 1 <= limit <= 100:
                raise PolicyError("Git history limit must be 1..100")
            argv += ["log", "--no-show-signature", "--max-count=" + str(limit), "--format=%H%x09%aI%x09%s"]
        else:
            if set(params) - {"cwd", "paths"}:
                raise PolicyError("Diff does not accept command options")
            paths = params.get("paths", [])
            if not isinstance(paths, list) or len(paths) > 20:
                raise PolicyError("Diff paths must be a bounded list")
            guarded = [self.commander._relative(path) for path in paths]
            argv += ["diff", "--no-ext-diff", "--no-textconv", "--", *(guarded or ["."])]
            # Exclude known credential files even if committed to the project.
            argv += [":(exclude,glob)**/.env*", ":(exclude,glob)**/*.key", ":(exclude,glob)**/*.pem", ":(exclude,glob)**/secrets/**", ":(exclude,glob)**/credentials*", ":(exclude,glob)**/.aws/**", ":(exclude,glob)**/.ssh/**"]
        return argv, cwd

    def _tests(self, params):
        self._params(params, {"cwd", "start_dir", "pattern", "verbosity", "modules"})
        cwd, verbosity = params.get("cwd", "."), params.get("verbosity", "normal")
        if verbosity not in {"normal", "verbose", "quiet"}:
            raise PolicyError("Unknown test verbosity")
        self.commander._path(cwd, root_allowed=True)
        argv = ["python", "-m", "unittest"]
        if "modules" in params:
            if "start_dir" in params or "pattern" in params:
                raise PolicyError("Choose modules or discovery, not both")
            modules = params["modules"]
            if not isinstance(modules, list) or not 1 <= len(modules) <= 20 or any(not isinstance(module, str) or len(module) > 200 or not re.fullmatch(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*", module) for module in modules):
                raise PolicyError("Test module names must be bounded dotted Python identifiers")
            argv += modules
        else:
            start, pattern = params.get("start_dir", "tests"), params.get("pattern", "test_*.py")
            if not isinstance(start, str):
                raise PolicyError("Test discovery directory must be a workspace path")
            directory, _ = self.commander._path((Path(cwd) / start).as_posix(), root_allowed=True)
            if not directory.is_dir() or not isinstance(pattern, str) or len(pattern) > 100 or not re.fullmatch(r"[A-Za-z0-9_.*?\[\]-]+\.py", pattern):
                raise PolicyError("Select an existing workspace test directory and a Python filename pattern")
            argv += ["discover", "-s", start, "-p", pattern]
        if verbosity != "normal":
            argv.append("-v" if verbosity == "verbose" else "-q")
        return argv, cwd

    def preview(self, name, params, lease_id, principal="master"):
        if name == "filesystem.write":
            self._params(params, {"path", "content", "expected_sha256"})
            resource, capability = self._workspace_resource(params.get("path")), "filesystem.write"
            self._authorize(lease_id, principal, capability, resource)
            result = self.commander.preview_write(params["path"], params.get("content"), params.get("expected_sha256"))
        elif name in {"git.status", "git.log", "git.diff", "tests.run"}:
            argv, cwd = self._tests(params) if name == "tests.run" else self._git(name, params)
            resource, capability = self._workspace_resource(cwd), "tests.run" if name == "tests.run" else "git.read"
            self._authorize(lease_id, principal, capability, resource)
            result = self.commander.preview_command(argv, cwd)
        elif name == "process.run":
            self._params(params, {"command", "params"})
            selected = params.get("command")
            if selected not in {"git.status", "git.log", "git.diff", "tests.run"}:
                raise PolicyError("Process execution is limited to native Git read commands and unittest")
            nested = params.get("params", {})
            argv, cwd = self._tests(nested) if selected == "tests.run" else self._git(selected, nested)
            resource, capability = self._workspace_resource(cwd), "process.run"
            self._authorize(lease_id, principal, capability, resource)
            result = self.commander.preview_command(argv, cwd)
        else:
            raise PolicyError("This native tool has no approved mutation/command adapter")
        self.store.execute("INSERT INTO native_approvals VALUES (?,?,?,?,?,?,?)", (result["id"], name, principal, capability, resource, hashlib.sha256(canonical_json(params).encode()).hexdigest(), time.time()))
        self.store.event("NATIVE_PREVIEW", {"approval_id": result["id"], "tool": name, "principal": principal, "resource": resource})
        return {**result, "native_tool": name, "required_capability": capability, "resource": resource, "human_gate": True}

    def execute(self, approval_id, lease_id, principal="master"):
        row = self.store.one("SELECT * FROM native_approvals WHERE approval_id=?", (approval_id,))
        if not row or row["principal"] != principal:
            raise PolicyError("Native approval belongs to another principal or adapter")
        self._authorize(lease_id, principal, row["capability"], row["resource"])
        if row["tool"].startswith("browser."):
            raise PolicyError("Browser approval execution uses the asynchronous browser.execute native invocation")
        receipt = self.commander.execute(approval_id)
        self.store.event("NATIVE_EXECUTED", {"approval_id": approval_id, "tool": row["tool"], "principal": principal, "ok": receipt["ok"], "evidence": receipt.get("evidence")})
        return redact(receipt)

    async def invoke(self, name, params, lease_id, principal="master"):
        correlation_id = uid()
        try:
            if name in {"filesystem.write", "git.status", "git.log", "git.diff", "tests.run", "process.run"}:
                return self.preview(name, params, lease_id, principal)
            if name == "filesystem.list":
                self._params(params, {"path"})
                path = params.get("path", ".")
                resource = self._workspace_resource(path)
                self._authorize(lease_id, principal, "filesystem.read", resource)
                result = self.commander.list_files(path)
            elif name == "filesystem.read":
                self._params(params, {"path"})
                resource = self._workspace_resource(params.get("path"))
                self._authorize(lease_id, principal, "filesystem.read", resource)
                result = self.commander.read_file(params["path"])
            elif name == "filesystem.search":
                self._params(params, {"path", "query"})
                path = params.get("path", ".")
                resource = self._workspace_resource(path)
                self._authorize(lease_id, principal, "filesystem.read", resource)
                result = self.commander.search(params.get("query"), path)
            elif name == "local.http":
                self._params(params, {"url"})
                resource = self._local_url(params.get("url"))
                self._authorize(lease_id, principal, "local.http", resource)
                result = await asyncio.to_thread(self._local_get, resource)
            elif name in {"browser.navigate", "browser.interact"}:
                self._params(params, {"source_id", "action"})
                source = self.store.one("SELECT * FROM sources WHERE id=? AND allowed=1", (params.get("source_id"),))
                if not source or self.browser is None:
                    raise PolicyError("Browser source or optional adapter is unavailable")
                resource = "fixture" if source["url"].startswith("fixture://") else source["domain"]
                self._authorize(lease_id, principal, name, resource)
                action = params.get("action") or {"type": "navigate"}
                if not isinstance(action, dict) or (name == "browser.navigate" and action.get("type") != "navigate") or (name == "browser.interact" and action.get("type") not in {"click", "fill"}):
                    raise PolicyError("Browser action does not match its granted capability")
                result = await self.browser.dry_run(source["id"], action)
                if result.get("approval_id"):
                    self.store.execute("INSERT INTO native_approvals VALUES (?,?,?,?,?,?,?)", (result["approval_id"], name, principal, name, resource, hashlib.sha256(canonical_json(params).encode()).hexdigest(), time.time()))
            elif name == "browser.execute":
                self._params(params, {"approval_id"})
                binding = self.store.one("SELECT * FROM native_approvals WHERE approval_id=? AND tool='browser.interact'", (params.get("approval_id"),))
                if not binding or binding["principal"] != principal or self.browser is None:
                    raise PolicyError("Browser action has no native owner/capability binding")
                resource = binding["resource"]
                self._authorize(lease_id, principal, "browser.interact", resource)
                result = await self.browser.execute(params["approval_id"])
            else:
                raise PolicyError("Native tool is unsupported or optional/unconfigured")
            artifact = self.store.put_evidence(canonical_json(redact(result)).encode(), "native.result", correlation_id, {"tool": name, "principal": principal, "resource": redact(resource)}, suffix=".json")
            self.store.event("NATIVE_INVOKED", {"tool": name, "principal": principal, "resource": redact(resource), "evidence_id": artifact["id"]}, correlation_id)
            return {"tool": name, "result": redact(result), "evidence": artifact, "correlation_id": correlation_id}
        except BaseException as exc:
            self.store.event("NATIVE_REJECTED_OR_FAILED", {"tool": name, "principal": principal, "error_type": type(exc).__name__}, correlation_id)
            raise

    @staticmethod
    def _local_url(url):
        if not isinstance(url, str) or len(url) > 2048 or any(ord(char) < 32 for char in url):
            raise PolicyError("Invalid local HTTP URL")
        try:
            parsed = urllib.parse.urlsplit(url)
            port = parsed.port
        except ValueError as exc:
            raise PolicyError("Invalid local HTTP endpoint") from exc
        if parsed.scheme not in {"http", "https"} or parsed.hostname not in {"127.0.0.1", "::1"} or parsed.username is not None or parsed.password is not None or parsed.fragment or port is not None and not 1024 <= port <= 65535:
            raise PolicyError("Local HTTP requires an explicitly selected numeric loopback endpoint")
        return url

    def _local_get(self, url):
        parsed = urllib.parse.urlsplit(self._local_url(url))
        client_type = http.client.HTTPSConnection if parsed.scheme == "https" else http.client.HTTPConnection
        timeout = min(5, self.settings.job_timeout)
        deadline = time.monotonic() + timeout
        connection = client_type(parsed.hostname, parsed.port, timeout=timeout)
        active = [None]
        def expire():
            transport = active[0] if active[0] is not None else connection.sock
            if transport is not None:
                try:
                    transport.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
        timer = threading.Timer(timeout, expire)
        timer.daemon = True
        timer.start()
        try:
            connection.request("GET", urllib.parse.urlunsplit(("", "", parsed.path or "/", parsed.query, "")), headers={"Accept-Encoding": "identity", "Connection": "close"})
            active[0] = connection.sock
            response = connection.getresponse()
            if 300 <= response.status < 400:
                raise PolicyError("Local HTTP redirects are unsupported")
            mime = response.getheader("Content-Type", "").split(";", 1)[0].strip().lower()
            if mime not in {"application/json", "text/plain", "text/html"} or response.getheader("Content-Encoding", "identity") not in {"", "identity"}:
                raise PolicyError("Local HTTP response type is unsupported")
            maximum = min(128000, self.settings.max_bytes)
            chunks, total = [], 0
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise PolicyError("Local HTTP response deadline exceeded")
                if active[0] is not None:
                    active[0].settimeout(remaining)
                chunk = response.read1(min(65536, maximum + 1 - total))
                if not chunk:
                    break
                total += len(chunk)
                if total > maximum:
                    raise PolicyError("Local HTTP response exceeds the size limit")
                chunks.append(chunk)
            raw = b"".join(chunks)
            return {"url": url, "status": response.status, "content_type": mime, "text": raw.decode("utf-8", "replace"), "sha256": hashlib.sha256(raw).hexdigest()}
        except (OSError, http.client.HTTPException) as exc:
            raise PolicyError("Local HTTP endpoint failed: " + type(exc).__name__) from exc
        finally:
            timer.cancel()
            connection.close()
