"""Real engine and subprocess checks for the MCP initialization boundary."""
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from danidin.config import Settings
from danidin.engine import Engine
from danidin.mcp import MCPServer, TOOL_BY_NAME
from danidin.storage import Store


class MCPCatalogTests(unittest.TestCase):
    def test_canonical_read_and_work_dispatch_tools_are_discoverable(self):
        self.assertTrue({"manager_status", "list_departments", "automation_status", "dispatch_work"}.issubset(TOOL_BY_NAME))
        schema = TOOL_BY_NAME["dispatch_work"]["inputSchema"]
        self.assertIn("idempotency_key", schema["required"])
        self.assertIn("department_id", schema["required"])
        self.assertNotIn("project_id", schema["required"])
        self.assertFalse(schema["additionalProperties"])


class MCPLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.settings = Settings(Path(self.tmp.name))
        self.engine = Engine(Store(self.settings), self.settings)
        self.server = MCPServer(self.engine)

    def tearDown(self):
        self.tmp.cleanup()

    def request(self, method, params=None):
        return asyncio.run(self.server.handle({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}))

    def initialized(self):
        return asyncio.run(self.server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}))

    def test_initialized_notification_before_initialize_does_not_unlock_tools(self):
        self.assertIsNone(self.initialized())
        response = self.request("tools/list")
        self.assertIn("error", response)
        self.assertFalse(self.server.initialized)

    def test_tools_are_rejected_until_initialized_notification(self):
        self.assertIn("result", self.request("initialize", {"protocolVersion": "2025-06-18"}))
        self.assertFalse(self.server.initialized)
        self.assertIn("error", self.request("tools/list"))
        self.assertIn("error", self.request("tools/call", {"name": "health", "arguments": {}}))
        self.assertIsNone(self.initialized())
        self.assertIn("tools", self.request("tools/list")["result"])

    def test_repeated_initialize_cannot_reset_a_session(self):
        first = self.request("initialize", {"protocolVersion": "2025-06-18"})
        self.initialized()
        duplicate = self.request("initialize", {"protocolVersion": "2024-11-05"})
        self.assertIn("error", duplicate)
        self.assertTrue(self.server.initialized)
        self.assertEqual(first["result"]["protocolVersion"], "2025-06-18")

    def test_current_protocol_revision_is_negotiated(self):
        response = self.request("initialize", {"protocolVersion": "2025-11-25"})
        self.assertEqual(response["result"]["protocolVersion"], "2025-11-25")

    def test_unknown_protocol_revision_offers_latest_supported_revision(self):
        response = self.request("initialize", {"protocolVersion": "2099-01-01"})
        self.assertEqual(response["result"]["protocolVersion"], "2025-11-25")

    def test_real_stdio_handshake_preserves_the_notification_boundary(self):
        messages = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25"}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "health", "arguments": {}}},
        ]
        env = {**os.environ, "DANI_DATA_DIR": self.tmp.name}
        result = subprocess.run([sys.executable, "-m", "danidin", "mcp"],
                                input="".join(json.dumps(item) + "\n" for item in messages),
                                text=True, capture_output=True, timeout=15, env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        responses = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual([item["id"] for item in responses], [1, 2, 3, 4])
        self.assertEqual(responses[0]["result"]["protocolVersion"], "2025-11-25")
        self.assertIn("error", responses[1])
        self.assertIn("tools", responses[2]["result"])
        self.assertFalse(responses[3]["result"]["isError"])

    def tool(self, name, arguments=None):
        response = self.request("tools/call", {"name": name, "arguments": arguments or {}})
        self.assertIn("result", response)
        self.assertFalse(response["result"]["isError"], response["result"])
        return json.loads(response["result"]["content"][0]["text"])

    def test_manager_department_and_automation_tools_read_canonical_engine_services(self):
        self.request("initialize", {"protocolVersion": "2025-11-25"})
        self.initialized()
        names = {item["name"] for item in self.request("tools/list")["result"]["tools"]}
        self.assertTrue({"manager_status", "list_departments", "automation_status", "dispatch_work"}.issubset(names))
        self.assertEqual(self.tool("manager_status"), self.engine.marathon.status())
        self.assertEqual(self.tool("list_departments"), self.engine.enterprise.departments())
        self.assertEqual(self.tool("automation_status"), self.engine.marathon.loop_status())
        self.engine.marathon.install_loops()
        self.assertEqual(len(self.tool("automation_status")), 5)
        self.assertEqual(self.tool("manager_status")["automation_count"], 5)

    def test_dispatch_work_queues_one_canonical_assignment_on_idempotent_replay(self):
        self.request("initialize", {"protocolVersion": "2025-11-25"})
        self.initialized()
        (self.settings.fixtures_dir / "report.txt").write_text("Verified fixture source")
        source = self.engine.create_source("fixture://report.txt", license="CC0")
        args = {"title": "Fixture review", "outcome": "Record sourced facts",
                "source_ids": [source["id"]], "department_id": "board", "idempotency_key": "mcp-assignment-1"}
        first = self.tool("dispatch_work", args)
        second = self.tool("dispatch_work", args)
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(first["mission_id"], second["mission_id"])
        self.assertEqual(first["canonical_manager"], "Dani-Din")
        self.assertEqual(first["mission_status"], "READY")
        self.assertFalse(first["grants_tool_authority"])
        self.assertEqual(self.engine.store.one("SELECT count(*) n FROM enterprise_assignments")["n"], 1)
        self.assertEqual(self.engine.store.one("SELECT count(*) n FROM missions")["n"], 1)

    def test_dispatch_work_requires_key_and_does_not_authorize_a_source(self):
        self.request("initialize", {"protocolVersion": "2025-11-25"})
        self.initialized()
        args = {"title": "Review", "outcome": "Inspect evidence", "source_ids": ["unknown"], "department_id": "board"}
        no_key = self.request("tools/call", {"name": "dispatch_work", "arguments": args})
        self.assertTrue(no_key["result"]["isError"])
        args["idempotency_key"] = "blocked-mcp-assignment"
        unknown_source = self.request("tools/call", {"name": "dispatch_work", "arguments": args})
        self.assertTrue(unknown_source["result"]["isError"])
        self.assertEqual(self.engine.store.one("SELECT count(*) n FROM missions")["n"], 0)
        self.assertEqual(self.engine.store.one("SELECT count(*) n FROM sources")["n"], 0)


if __name__ == "__main__":
    unittest.main()
