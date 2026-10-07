"""Read-only bridge tests use a real local stdio fixture, not an external desktop."""
import importlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest


FIXTURE = r'''
import json, os, pathlib, select, subprocess, sys, time
mode = sys.argv[1]
trace = pathlib.Path(sys.argv[2])
initialized = False
for line in sys.stdin:
    message = json.loads(line)
    with trace.open("a", encoding="utf-8") as output:
        output.write(json.dumps(message) + "\n")
    method = message.get("method")
    if method == "notifications/initialized":
        initialized = True
        continue
    if method == "initialize":
        result = {"protocolVersion": "2099-01-01" if mode == "bad_version" else "2025-11-25",
                  "capabilities": {"tools": {}}, "serverInfo": {"name": "desktop-commander-fixture", "version": "fixture-only"}}
    elif method == "tools/list":
        if not initialized:
            raise SystemExit("missing initialized notification")
        names = ["read_file", "list_directory", "get_file_info", "read_multiple_files", "write_file", "start_process"]
        if mode == "pages" and not message.get("params", {}).get("cursor"):
            result = {"tools": [{"name": "read_file", "inputSchema": {"type": "object"}}], "nextCursor": "page-2"}
        elif mode == "pages":
            result = {"tools": [{"name": "list_directory", "inputSchema": {"type": "object"}}]}
        else:
            result = {"tools": [{"name": name, "inputSchema": {"type": "object"}} for name in names]}
        if mode == "deep_schema":
            schema = {"type": "object"}
            for _ in range(200):
                schema = {"type": "object", "properties": {"nested": schema}}
            result["tools"][0]["inputSchema"] = schema
    elif method == "tools/call":
        if mode == "notifications":
            for index in range(12):
                print(json.dumps({"jsonrpc": "2.0", "method": "notifications/message", "params": {"index": index}}))
        if mode == "ping":
            print(json.dumps({"jsonrpc": "2.0", "id": "server-ping-1", "method": "ping"}), flush=True)
            reply = json.loads(sys.stdin.readline())
            with trace.open("a", encoding="utf-8") as output:
                output.write(json.dumps(reply) + "\n")
            if reply.get("id") != "server-ping-1" or reply.get("result") != {}:
                raise SystemExit("client did not answer server ping")
        if mode == "timeout":
            time.sleep(2)
        if mode == "oversize":
            print("X" * 300000, flush=True)
            continue
        if mode == "tool_error":
            result = {"content": [{"type": "text", "text": "fixture failure"}], "isError": True}
        else:
            args = message["params"]["arguments"]
            if message["params"]["name"] == "read_file":
                text = pathlib.Path(args["path"]).read_text(encoding="utf-8")
            else:
                text = json.dumps(args)
            result = {"content": [{"type": "text", "text": text}], "structuredContent": {"pid": os.getpid()}, "isError": False}
        if mode == "bad_content":
            result["content"] = [{"type": "text", "text": 123}]
        if mode == "bad_content_kind":
            result["content"] = [{"type": []}]
        if mode == "bad_structured":
            result["structuredContent"] = []
        if mode == "inherited_pipes":
            child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(1.8)"], start_new_session=True)
            result["structuredContent"]["detached_helper_pid"] = child.pid
        if mode == "rpc_error":
            print(json.dumps({"jsonrpc": "2.0", "id": message["id"], "error": {"code": -32602, "message": "fixture error"}}), flush=True)
            continue
    else:
        raise SystemExit("unexpected method")
    identity = message["id"] + 1 if mode == "wrong_id" and method == "tools/call" else message["id"]
    print(json.dumps({"jsonrpc": "2.0", "id": identity, "result": result}), flush=True)
    if mode == "idle_ping" and method == "tools/list":
        print(json.dumps({"jsonrpc": "2.0", "id": "idle-ping", "method": "ping"}), flush=True)
        ready, _, _ = select.select([sys.stdin], [], [], 0.5)
        if not ready:
            raise SystemExit("idle ping timed out")
        reply = json.loads(sys.stdin.readline())
        with trace.open("a", encoding="utf-8") as output:
            output.write(json.dumps(reply) + "\n")
        if reply.get("id") != "idle-ping" or reply.get("result") != {}:
            raise SystemExit("idle ping response invalid")
'''


class MCPClientTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.workspace = self.root / "private-workspace"
        self.workspace.mkdir(mode=0o700)
        self.note = self.workspace / "note.txt"
        self.note.write_text("real local fixture contents שלום", encoding="utf-8")
        self.fixture = self.root / "stdio_fixture.py"
        self.fixture.write_text(FIXTURE, encoding="utf-8")
        self.trace = self.root / "calls.jsonl"
        self.clients = []

    def tearDown(self):
        for client in self.clients:
            client.close()
        self.tmp.cleanup()

    def module(self):
        self.assertIsNotNone(importlib.util.find_spec("danidin.mcp_client"), "Optional read-only MCP bridge is not implemented")
        return importlib.import_module("danidin.mcp_client")

    def bridge(self, mode="normal", **changes):
        options = {"executable": str(Path(sys.executable).absolute()),
                   "args": [str(self.fixture), mode, str(self.trace)],
                   "workspace": str(self.workspace), "owner_configured": True,
                   "request_timeout": 0.3, "max_message_bytes": 131072}
        options.update(changes)
        client = self.module().DesktopCommanderBridge(**options)
        self.clients.append(client)
        return client

    def calls(self):
        return [json.loads(line) for line in self.trace.read_text().splitlines()] if self.trace.exists() else []

    def test_absence_is_unconfigured_without_starting_a_process(self):
        client = self.module().DesktopCommanderBridge()
        self.clients.append(client)
        self.assertEqual(client.status()["status"], "UNCONFIGURED")
        self.assertFalse(client.status()["connected"])
        with self.assertRaises(self.module().MCPClientError):
            client.connect()

    def test_owner_configuration_and_absolute_executable_are_required(self):
        for options in ({"owner_configured": False}, {"executable": "python"}, {"args": ["relative.py"]}):
            with self.subTest(options=options):
                client = self.bridge(**options)
                self.assertEqual(client.status()["status"], "UNCONFIGURED")
                with self.assertRaises(self.module().MCPClientError):
                    client.connect()
        self.assertFalse(self.trace.exists())

    def test_control_characters_in_configuration_are_rejected_as_client_errors(self):
        for options in ({"executable": str(Path(sys.executable).absolute()) + "\x00"},
                        {"workspace": str(self.workspace) + "\x00"}):
            with self.subTest(options=options):
                client = self.bridge(**options)
                self.assertEqual(client.status()["status"], "UNCONFIGURED")
                with self.assertRaises(self.module().MCPClientError):
                    client.connect()

    def test_real_handshake_discovery_and_two_reads_use_one_persistent_process(self):
        client = self.bridge()
        client.connect()
        first = client.call_tool("read_file", {"path": "note.txt"})
        second = client.call_tool("read_file", {"path": str(self.note)})
        self.assertEqual(first["content"][0]["text"], self.note.read_text())
        self.assertEqual(first["structuredContent"]["pid"], second["structuredContent"]["pid"])
        self.assertTrue(client.status()["connected"])
        calls = self.calls()
        self.assertEqual([call["method"] for call in calls], ["initialize", "notifications/initialized", "tools/list", "tools/call", "tools/call"])
        self.assertNotIn("id", calls[1])
        self.assertEqual({tool["name"] for tool in client.tools}, {"read_file", "list_directory", "get_file_info", "read_multiple_files"})
        client.close()
        self.assertFalse(client.status()["connected"])

    def test_discovery_reads_all_pages(self):
        client = self.bridge("pages")
        client.connect()
        self.assertEqual({tool["name"] for tool in client.tools}, {"read_file", "list_directory"})
        self.assertEqual(self.calls()[3]["params"], {"cursor": "page-2"})

    def test_write_process_and_url_tools_are_blocked_before_the_server_call(self):
        client = self.bridge()
        client.connect()
        for name, args in [("write_file", {"path": "note.txt", "content": "bad"}),
                           ("start_process", {"command": "true", "timeout_ms": 20}),
                           ("read_file", {"path": "https://example.org/", "isUrl": True})]:
            with self.subTest(tool=name), self.assertRaises(self.module().MCPClientError):
                client.call_tool(name, args)
        self.assertEqual(len(self.calls()), 3)
        self.assertEqual(self.note.read_text(), "real local fixture contents שלום")

    def test_paths_outside_workspace_secret_files_and_symlinks_are_rejected(self):
        client = self.bridge()
        client.connect()
        outside = self.root / "outside.txt"
        outside.write_text("outside")
        (self.workspace / ".env").write_text("private")
        paths = ["../outside.txt", str(outside), ".env"]
        if hasattr(os, "symlink"):
            (self.workspace / "linked.txt").symlink_to(outside)
            paths.append("linked.txt")
        for path in paths:
            with self.subTest(path=path), self.assertRaises(self.module().MCPClientError):
                client.call_tool("read_file", {"path": path})
        self.assertEqual(len(self.calls()), 3)

    def test_read_multiple_files_checks_every_path(self):
        client = self.bridge()
        client.connect()
        with self.assertRaises(self.module().MCPClientError):
            client.call_tool("read_multiple_files", {"paths": ["note.txt", "../outside.txt"]})
        result = client.call_tool("read_multiple_files", {"paths": ["note.txt"]})
        self.assertEqual(json.loads(result["content"][0]["text"])["paths"], [str(self.note)])

    def test_wrong_response_id_fails_closed(self):
        client = self.bridge("wrong_id")
        client.connect()
        with self.assertRaisesRegex(self.module().MCPClientError, "[Ii][Dd]"):
            client.call_tool("read_file", {"path": "note.txt"})
        self.assertFalse(client.status()["connected"])

    def test_valid_server_ping_is_answered_while_waiting_for_a_tool_result(self):
        client = self.bridge("ping")
        client.connect()
        try:
            result = client.call_tool("read_file", {"path": "note.txt"})
        except self.module().MCPClientError as exc:
            self.fail("A compliant server ping must not break the pending tool request: " + str(exc))
        self.assertEqual(result["content"][0]["text"], self.note.read_text())
        reply = self.calls()[-1]
        self.assertEqual(reply, {"jsonrpc": "2.0", "id": "server-ping-1", "result": {}})
        self.assertTrue(client.status()["connected"])

    def test_bounded_notification_burst_does_not_discard_the_tool_response(self):
        client = self.bridge("notifications")
        client.connect()
        try:
            result = client.call_tool("read_file", {"path": "note.txt"})
        except self.module().MCPClientError as exc:
            self.fail("A bounded notification burst must not overflow before its tool result: " + str(exc))
        self.assertEqual(result["content"][0]["text"], self.note.read_text())
        self.assertTrue(client.status()["connected"])

    @unittest.skipUnless(os.name == "posix", "POSIX fixture stdin select timeout")
    def test_persistent_peer_ping_is_answered_while_no_application_request_is_pending(self):
        client = self.bridge("idle_ping")
        client.connect()
        deadline = time.monotonic() + 0.6
        while time.monotonic() < deadline:
            replies = [item for item in self.calls() if item.get("id") == "idle-ping"]
            if replies:
                break
            time.sleep(0.01)
        self.assertEqual(replies, [{"jsonrpc": "2.0", "id": "idle-ping", "result": {}}])
        self.assertTrue(client.status()["connected"])

    def test_invalid_content_and_structured_result_are_not_success(self):
        for mode in ["bad_content", "bad_structured", "bad_content_kind"]:
            with self.subTest(mode=mode):
                client = self.bridge(mode)
                client.connect()
                try:
                    with self.assertRaises(self.module().MCPClientError):
                        client.call_tool("read_file", {"path": "note.txt"})
                except TypeError:
                    self.fail("Malformed content type must be rejected with bounded session cleanup")
                self.assertFalse(client.status()["connected"])

    def test_extreme_timeout_is_unconfigured_without_numeric_overflow(self):
        client = self.bridge(request_timeout=10 ** 400)
        try:
            status = client.status()
        except OverflowError:
            self.fail("Unsupported timeout must produce UNCONFIGURED instead of numeric overflow")
        self.assertEqual(status["status"], "UNCONFIGURED")
        with self.assertRaises(self.module().MCPClientError):
            client.connect()

    def test_deep_tool_schema_is_rejected_and_the_session_is_closed(self):
        client = self.bridge("deep_schema")
        try:
            with self.assertRaises(self.module().MCPClientError):
                client.connect()
        except RecursionError:
            self.fail("Overly nested tool schema must fail with bounded cleanup, not recursion overflow")
        self.assertFalse(client.status()["connected"])
        self.assertIsNone(client._process)

    @unittest.skipUnless(os.name == "posix", "POSIX inherited-pipe regression fixture")
    def test_close_is_bounded_when_a_detached_helper_holds_output_pipes(self):
        client = self.bridge("inherited_pipes")
        client.connect()
        result = client.call_tool("read_file", {"path": "note.txt"})
        started = time.monotonic()
        client.close()
        self.assertLess(time.monotonic() - started, 0.8)
        self.assertFalse(client.status()["connected"])

    @unittest.skipUnless(os.name == "posix", "POSIX literal filename check")
    def test_native_filename_characters_are_not_treated_as_another_platforms_separator(self):
        note = self.workspace / "literal\\name.txt"
        note.write_text("Native filename readback")
        client = self.bridge()
        client.connect()
        try:
            result = client.call_tool("read_file", {"path": note.name})
        except self.module().MCPClientError as exc:
            self.fail("An in-workspace native filename must be readable: " + str(exc))
        self.assertEqual(result["content"][0]["text"], "Native filename readback")

    def test_protected_workspace_root_cannot_bypass_secret_path_restrictions(self):
        workspace = self.root / ".aws"
        workspace.mkdir(mode=0o700)
        (workspace / "note.txt").write_text("credential directory")
        client = self.bridge(workspace=str(workspace))
        self.assertEqual(client.status()["status"], "UNCONFIGURED")
        with self.assertRaises(self.module().MCPClientError):
            client.connect()
        self.assertFalse(self.trace.exists())

    def test_protocol_and_tool_errors_are_not_success(self):
        for mode in ["tool_error", "rpc_error"]:
            with self.subTest(mode=mode):
                client = self.bridge(mode)
                client.connect()
                with self.assertRaises(self.module().MCPClientError):
                    client.call_tool("read_file", {"path": "note.txt"})
        client = self.bridge("bad_version")
        with self.assertRaises(self.module().MCPClientError):
            client.connect()
        self.assertFalse(client.status()["connected"])

    def test_timeout_and_oversized_response_terminate_the_session(self):
        for mode in ["timeout", "oversize"]:
            with self.subTest(mode=mode):
                client = self.bridge(mode)
                client.connect()
                started = time.monotonic()
                with self.assertRaises(self.module().MCPClientError):
                    client.call_tool("read_file", {"path": "note.txt"})
                self.assertLess(time.monotonic() - started, 1.5)
                self.assertFalse(client.status()["connected"])

    @unittest.skipUnless(os.name == "posix", "POSIX private-directory mode check")
    def test_shared_workspace_is_not_accepted_as_private(self):
        self.workspace.chmod(0o755)
        client = self.bridge()
        self.assertEqual(client.status()["status"], "UNCONFIGURED")
        with self.assertRaises(self.module().MCPClientError):
            client.connect()
        self.assertFalse(self.trace.exists())


if __name__ == "__main__":
    unittest.main()
