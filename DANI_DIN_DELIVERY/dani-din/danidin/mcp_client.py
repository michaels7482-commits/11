"""Optional owner-configured, read-only stdio MCP adapter.

No installation, network transport, shell, mutation or process tool is exposed.
The explicitly trusted server executable still runs with the owner's OS rights;
client path checks and tool selection do not constitute an OS sandbox. Do not
attach this adapter to a worker without the application's permission/lease gate.
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import copy
import json
import os
from pathlib import Path
import queue
import signal
import stat
import subprocess
import threading
import time

from .commander import DesktopCommander


class MCPClientError(RuntimeError):
    """A configuration, transport, protocol or tool operation was rejected."""


class _StdioProtocol(asyncio.SubprocessProtocol):
    """Nonblocking pipes let cleanup close streams held by detached children."""
    def __init__(self, bridge):
        self.bridge = bridge
        self.transport = None
        self.closed = False
        self.buffer = bytearray()
        self.diagnostic_bytes = 0
        self.exited = asyncio.Event()
        self.request_window = time.monotonic()
        self.server_requests = 0

    def connection_made(self, transport):
        self.transport = transport

    def fail(self, message):
        if self.closed or self.bridge._failure:
            return
        self.bridge._failure = MCPClientError(message)
        self.bridge._kill()
        self.transport.close()
        try:
            self.bridge._messages.put_nowait(self.bridge._failure)
        except queue.Full:
            pass

    def pipe_data_received(self, fd, data):
        if self.closed:
            return
        if fd == 2:
            self.diagnostic_bytes += len(data)
            if self.diagnostic_bytes > self.bridge.max_message_bytes:
                self.fail("MCP server exceeded its diagnostic output limit")
            return
        if fd != 1:
            return
        self.buffer.extend(data)
        while self.buffer:
            end = self.buffer.find(b"\n")
            if end < 0:
                if len(self.buffer) >= self.bridge.max_message_bytes:
                    self.fail("MCP response exceeds the frame limit")
                return
            if end + 1 > self.bridge.max_message_bytes:
                self.fail("MCP response exceeds the frame limit")
                return
            raw = bytes(self.buffer[:end + 1])
            del self.buffer[:end + 1]
            try:
                message = json.loads(raw.decode("utf-8"))
                pending, count = [(message, 0)], 0
                while pending:
                    value, depth = pending.pop()
                    count += 1
                    if depth > 32 or count > 10000:
                        raise ValueError("JSON complexity limit")
                    if isinstance(value, dict):
                        pending.extend((item, depth + 1) for item in value.values())
                    elif isinstance(value, list):
                        pending.extend((item, depth + 1) for item in value)
            except (ValueError, UnicodeError, RecursionError):
                self.fail("MCP server returned invalid or overly complex JSON")
                return
            if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
                self.fail("MCP server returned an invalid JSON-RPC message")
                return
            if isinstance(message.get("method"), str) and "id" in message:
                timestamp = time.monotonic()
                if timestamp - self.request_window >= 1:
                    self.request_window, self.server_requests = timestamp, 0
                self.server_requests += 1
                identity = message["id"]
                if self.server_requests > 32 or type(identity) not in {str, int} or isinstance(identity, str) and len(identity) > 2048:
                    self.fail("MCP server request rate or identity exceeds its limit")
                    return
                if message["method"] == "ping" and isinstance(message.get("params", {}), dict):
                    reply = {"jsonrpc": "2.0", "id": identity, "result": {}}
                else:
                    reply = {"jsonrpc": "2.0", "id": identity,
                             "error": {"code": -32601, "message": "Client method is not supported"}}
                self.transport.get_pipe_transport(0).write((json.dumps(reply) + "\n").encode("utf-8"))
                continue
            try:
                self.bridge._messages.put_nowait(message)
            except queue.Full:
                self.fail("MCP server exceeded the message queue limit")
                return

    def pipe_connection_lost(self, fd, exc):
        if fd == 1 and not self.closed:
            self.fail("MCP server closed its output")

    def process_exited(self):
        self.exited.set()


class DesktopCommanderBridge:
    ALLOWED_TOOLS = frozenset({"read_file", "list_directory", "get_file_info", "read_multiple_files"})
    PROTOCOL_VERSIONS = frozenset({"2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"})

    def __init__(self, *, executable=None, args=(), workspace=None, owner_configured=False,
                 request_timeout=5.0, max_message_bytes=131072):
        self.executable, self.args, self.workspace = executable, args, workspace
        self.owner_configured = owner_configured
        self.request_timeout, self.max_message_bytes = request_timeout, max_message_bytes
        self._process = None
        self._ready = False
        self._tools = {}
        self._server_info = {}
        self._lock = threading.RLock()
        self._request_id = 0
        self._io_loop = None
        self._io_thread = None
        self._protocol = None
        self._messages = queue.Queue(maxsize=64)
        self._failure = None

    def _configuration(self):
        if self.owner_configured is not True or not isinstance(self.executable, str) or not isinstance(self.workspace, str):
            raise MCPClientError("Explicit owner configuration, executable and private workspace are required")
        executable, workspace = Path(self.executable), Path(self.workspace)
        if not executable.is_absolute() or not executable.is_file() or not os.access(executable, os.X_OK):
            raise MCPClientError("Server executable must be an existing absolute executable path")
        if executable.name.lower() in {"npx", "npm", "pnpm", "yarn", "npx.cmd", "npm.cmd"}:
            raise MCPClientError("Package launchers and automatic installation are unsupported")
        if not isinstance(self.args, (list, tuple)) or len(self.args) > 30 or any(
                not isinstance(arg, str) or len(arg) > 4096 or any(ord(c) < 32 for c in arg) for arg in self.args):
            raise MCPClientError("Server arguments must be bounded strings")
        for arg in self.args:
            if arg.lower().endswith((".py", ".js", ".mjs", ".cjs")):
                script = Path(arg)
                if not script.is_absolute() or not script.is_file() or script.is_symlink():
                    raise MCPClientError("Server script must be an existing absolute non-symlink path")
        if executable.name.lower().startswith(("python", "node")) and self.args:
            if not Path(self.args[0]).is_absolute() or not Path(self.args[0]).is_file():
                raise MCPClientError("Interpreter configuration requires an explicit absolute server script")
        if not workspace.is_absolute() or workspace.is_symlink() or not workspace.is_dir():
            raise MCPClientError("Private workspace must be an existing absolute non-symlink directory")
        workspace = workspace.resolve()
        if workspace == Path(workspace.anchor):
            raise MCPClientError("The filesystem root cannot be the private workspace")
        if any(part.lower() in DesktopCommander._PRIVATE_DIRS or DesktopCommander._SECRET.search(part) for part in workspace.parts):
            raise MCPClientError("Credential directories cannot be selected as an MCP workspace")
        if os.name == "posix":
            info = workspace.stat()
            if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
                raise MCPClientError("Private workspace must be owned by the current user and owner-only")
        if type(self.request_timeout) not in {float, int} or not 0.05 <= self.request_timeout <= 30:
            raise MCPClientError("Request timeout must be finite and between 0.05 and 30 seconds")
        if type(self.max_message_bytes) is not int or not 1024 <= self.max_message_bytes <= 2_100_000:
            raise MCPClientError("Message limit must be between 1024 and 2100000 bytes")
        return executable, workspace

    def status(self):
        try:
            self._configuration()
            configured = True
        except (MCPClientError, OSError, ValueError):
            configured = False
        connected = bool(self._ready and self._process is not None and self._process.get_returncode() is None and not self._failure)
        return {"status": "UP" if connected else "DOWN" if configured else "UNCONFIGURED",
                "connected": connected, "required_for_boot": False, "read_only": True,
                "transport": "stdio", "server_info": copy.deepcopy(self._server_info) if connected else {},
                "tools": sorted(self._tools) if connected else [], "os_sandbox": False}

    @property
    def tools(self):
        return [copy.deepcopy(value) for value in self._tools.values()]

    def _kill(self):
        process = self._process
        if process is None:
            return
        try:
            if os.name == "posix":
                os.killpg(process.get_pid(), signal.SIGKILL)
            else:
                process.kill()
        except (OSError, ProcessLookupError):
            pass

    def _send(self, message, deadline):
        raw = (json.dumps(message, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        if len(raw) > self.max_message_bytes:
            raise MCPClientError("MCP request exceeds the message limit")
        completed = concurrent.futures.Future()

        def write():
            try:
                pipe = self._process.get_pipe_transport(0)
                if pipe is None or pipe.is_closing():
                    raise MCPClientError("MCP request stream is closed")
                pipe.write(raw)
                completed.set_result(None)
            except Exception as exc:
                completed.set_exception(exc)

        self._io_loop.call_soon_threadsafe(write)
        try:
            completed.result(timeout=max(0, deadline - time.monotonic()))
        except concurrent.futures.TimeoutError:
            raise MCPClientError("MCP request write timed out") from None
        except Exception as exc:
            raise MCPClientError("MCP request stream failed") from exc

    def _request(self, method, params=None):
        self._request_id += 1
        identity = self._request_id
        deadline = time.monotonic() + self.request_timeout
        self._send({"jsonrpc": "2.0", "id": identity, "method": method, "params": params or {}}, deadline)
        notifications = 0
        while True:
            if self._failure:
                raise self._failure
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise MCPClientError("MCP request timed out")
            try:
                message = self._messages.get(timeout=remaining)
            except queue.Empty:
                raise MCPClientError("MCP request timed out") from None
            if isinstance(message, MCPClientError):
                raise message
            if "id" not in message and isinstance(message.get("method"), str):
                notifications += 1
                if notifications > 32:
                    raise MCPClientError("MCP notification limit exceeded")
                continue
            if type(message.get("id")) is not int or message["id"] != identity or "method" in message:
                raise MCPClientError("MCP response ID does not match the request")
            if "error" in message:
                raise MCPClientError("MCP server returned a protocol error")
            if not isinstance(message.get("result"), dict):
                raise MCPClientError("MCP result must be an object")
            return message["result"]

    def connect(self):
        with self._lock:
            if self.status()["connected"]:
                return self.status()
            self.close()
            executable, workspace = self._configuration()
            self._workspace = workspace
            self._failure = None
            self._messages = queue.Queue(maxsize=64)
            env = {key: os.environ[key] for key in ("PATH", "LANG", "LC_ALL", "SystemRoot", "WINDIR") if key in os.environ}
            try:
                self._io_loop = asyncio.new_event_loop()
                self._io_thread = threading.Thread(target=self._io_loop.run_forever, name="mcp-stdio-loop", daemon=True)
                self._io_thread.start()
                launching = asyncio.run_coroutine_threadsafe(
                    self._io_loop.subprocess_exec(lambda: _StdioProtocol(self), str(executable), *self.args,
                                                  cwd=workspace, env=env, stdin=subprocess.PIPE,
                                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                                  start_new_session=os.name == "posix"), self._io_loop)
                self._process, self._protocol = launching.result(timeout=self.request_timeout)
                initialization = self._request("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                                "clientInfo": {"name": "dani-din-read-only", "version": "1.0"}})
                if initialization.get("protocolVersion") not in self.PROTOCOL_VERSIONS:
                    raise MCPClientError("MCP server negotiated an unsupported protocol version")
                capabilities = initialization.get("capabilities")
                info = initialization.get("serverInfo")
                if not isinstance(capabilities, dict) or not isinstance(capabilities.get("tools"), dict) or not isinstance(info, dict):
                    raise MCPClientError("MCP server did not advertise its tool capability and identity")
                if not isinstance(info.get("name"), str) or not isinstance(info.get("version"), str):
                    raise MCPClientError("MCP server identity is incomplete")
                self._server_info = {"name": info["name"][:200], "version": info["version"][:200],
                                     "protocol_version": initialization["protocolVersion"]}
                self._send({"jsonrpc": "2.0", "method": "notifications/initialized"}, time.monotonic() + self.request_timeout)
                cursor, seen, count = None, set(), 0
                for _ in range(8):
                    discovered = self._request("tools/list", {"cursor": cursor} if cursor else {})
                    tools = discovered.get("tools")
                    if not isinstance(tools, list):
                        raise MCPClientError("MCP discovery did not return a tool list")
                    count += len(tools)
                    if count > 128:
                        raise MCPClientError("MCP tool discovery limit exceeded")
                    for item in tools:
                        if not isinstance(item, dict) or not isinstance(item.get("name"), str) or not isinstance(item.get("inputSchema"), dict):
                            raise MCPClientError("MCP tool discovery returned an invalid schema")
                        if item["name"] in self.ALLOWED_TOOLS:
                            self._tools[item["name"]] = copy.deepcopy(item)
                    cursor = discovered.get("nextCursor")
                    if cursor is None:
                        break
                    if not isinstance(cursor, str) or not cursor or len(cursor) > 2048 or cursor in seen:
                        raise MCPClientError("MCP discovery returned an invalid repeated cursor")
                    seen.add(cursor)
                else:
                    raise MCPClientError("MCP discovery page limit exceeded")
                if not self._tools:
                    raise MCPClientError("MCP server exposes no supported read-only tools")
                self._ready = True
                return self.status()
            except Exception as exc:
                self.close()
                if isinstance(exc, MCPClientError):
                    raise
                raise MCPClientError("Configured MCP server could not be started") from exc

    def _path(self, value, *, directory=False):
        if not isinstance(value, str) or not value or len(value) > 2048 or any(ord(c) < 32 for c in value) or "://" in value:
            raise MCPClientError("MCP file path must be a bounded local workspace path")
        path = Path(value)
        if ".." in path.parts:
            raise MCPClientError("MCP file path cannot escape the workspace")
        candidate = path if path.is_absolute() else self._workspace / path
        try:
            relative = candidate.relative_to(self._workspace)
        except ValueError:
            raise MCPClientError("MCP file path is outside the private workspace") from None
        current = self._workspace
        for part in relative.parts:
            if part.lower() in DesktopCommander._PRIVATE_DIRS or DesktopCommander._SECRET.search(part):
                raise MCPClientError("Credential paths are unavailable to MCP file tools")
            current /= part
            if current.is_symlink():
                raise MCPClientError("Symlink paths are unavailable to MCP file tools")
        resolved = candidate.resolve()
        if not resolved.is_relative_to(self._workspace) or not resolved.exists():
            raise MCPClientError("MCP workspace path is missing or escapes the workspace")
        info = resolved.stat()
        if not stat.S_ISDIR(info.st_mode) and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1):
            raise MCPClientError("MCP paths must be regular files with one link or directories")
        if directory and not resolved.is_dir():
            raise MCPClientError("MCP listing requires a directory")
        return str(resolved)

    def _arguments(self, name, arguments):
        if not isinstance(arguments, dict):
            raise MCPClientError("MCP tool arguments must be an object")
        fields = {"read_file": {"path", "offset", "length"}, "list_directory": {"path", "depth"},
                  "get_file_info": {"path"}, "read_multiple_files": {"paths"}}[name]
        if set(arguments) - fields:
            raise MCPClientError("Unsupported arguments for the read-only MCP tool")
        result = dict(arguments)
        if name == "read_multiple_files":
            paths = result.get("paths")
            if not isinstance(paths, list) or not 1 <= len(paths) <= 20:
                raise MCPClientError("Read multiple files requires 1..20 workspace paths")
            result["paths"] = [self._path(path) for path in paths]
        else:
            result["path"] = self._path(result.get("path"), directory=name == "list_directory")
        limits = {"offset": (-1000, 1_000_000), "length": (1, 1000), "depth": (1, 3)}
        for key, (minimum, maximum) in limits.items():
            if key in result and (type(result[key]) is not int or not minimum <= result[key] <= maximum):
                raise MCPClientError("MCP read pagination is outside its limit")
        if name == "read_file":
            result.setdefault("length", 1000)
        if name == "list_directory":
            result.setdefault("depth", 1)
        return result

    def call_tool(self, name, arguments):
        with self._lock:
            if not self.status()["connected"]:
                raise MCPClientError("Optional MCP adapter is not connected")
            if name not in self.ALLOWED_TOOLS or name not in self._tools:
                raise MCPClientError("MCP tool is not an available approved read-only tool")
            safe_arguments = self._arguments(name, arguments)
            try:
                result = self._request("tools/call", {"name": name, "arguments": safe_arguments})
                if result.get("isError", False) is not False:
                    raise MCPClientError("MCP tool reported an execution error")
                if not isinstance(result.get("content"), list):
                    raise MCPClientError("MCP tool did not return valid content")
                for content in result["content"]:
                    if not isinstance(content, dict):
                        raise MCPClientError("MCP content must contain typed objects")
                    kind = content.get("type")
                    if not isinstance(kind, str):
                        raise MCPClientError("MCP content type must be a string")
                    if kind == "text":
                        valid = isinstance(content.get("text"), str)
                    elif kind in {"image", "audio"}:
                        valid = isinstance(content.get("data"), str) and isinstance(content.get("mimeType"), str)
                    elif kind == "resource_link":
                        valid = isinstance(content.get("uri"), str) and isinstance(content.get("name"), str)
                    elif kind == "resource":
                        resource = content.get("resource")
                        valid = isinstance(resource, dict) and isinstance(resource.get("uri"), str) and (
                            isinstance(resource.get("text"), str) or isinstance(resource.get("blob"), str))
                    else:
                        valid = False
                    if not valid:
                        raise MCPClientError("MCP content does not match its declared type")
                if "structuredContent" in result and not isinstance(result["structuredContent"], dict):
                    raise MCPClientError("MCP structured content must be an object")
                return result
            except MCPClientError:
                self.close()
                raise

    def close(self):
        with self._lock:
            self._ready = False
            loop, thread = self._io_loop, self._io_thread
            if loop is not None and thread is not None:
                async def release():
                    if self._protocol is not None:
                        self._protocol.closed = True
                    if self._process is not None:
                        self._kill()
                        self._process.close()
                    if self._protocol is not None:
                        try:
                            await asyncio.wait_for(self._protocol.exited.wait(), timeout=0.3)
                        except asyncio.TimeoutError:
                            pass
                    tasks = [task for task in asyncio.all_tasks(loop) if task is not asyncio.current_task()]
                    for task in tasks:
                        task.cancel()
                    if tasks:
                        await asyncio.gather(*tasks, return_exceptions=True)

                try:
                    asyncio.run_coroutine_threadsafe(release(), loop).result(timeout=0.5)
                except (concurrent.futures.TimeoutError, RuntimeError):
                    self._kill()
                loop.call_soon_threadsafe(loop.stop)
                thread.join(timeout=0.2)
                if not thread.is_alive():
                    loop.close()
            self._process = None
            self._protocol = None
            self._io_loop = None
            self._io_thread = None
            self._tools = {}
            self._server_info = {}

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, *_):
        self.close()
