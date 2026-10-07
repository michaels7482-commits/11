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
from danidin.mcp import MCPServer
from danidin.storage import Store


class MCPTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.settings=Settings(Path(self.tmp.name))
        self.engine=Engine(Store(self.settings),self.settings); self.server=MCPServer(self.engine)
    def tearDown(self): self.tmp.cleanup()
    def call(self,method,params={}):
        response=asyncio.run(self.server.handle(dict(jsonrpc="2.0",id=1,method=method,params=params)))
        if method=="initialize" and "result" in response:
            asyncio.run(self.server.handle(dict(jsonrpc="2.0",method="notifications/initialized")))
        return response
    def test_mcp_has_no_approval_authority_and_exact_tools(self):
        self.call("initialize",{"protocolVersion":"2025-06-18"})
        tools=self.call("tools/list")["result"]["tools"]
        self.assertIn("preview_command",{x["name"] for x in tools})
        self.assertNotIn("approve",{x["name"] for x in tools})
        value=self.call("tools/call",{"name":"decide","arguments":{}})["result"]
        self.assertTrue(value["isError"])
    def test_write_preview_cannot_execute_without_owner(self):
        self.call("initialize",{})
        preview=self.call("tools/call",{"name":"preview_write","arguments":{"path":"hello.txt","content":"שלום"}})["result"]
        self.assertFalse(preview["isError"])
        record=json.loads(preview["content"][0]["text"])
        result=self.call("tools/call",{"name":"execute_approved","arguments":{"approval_id":record["id"]}})["result"]
        self.assertTrue(result["isError"])
        self.assertFalse((self.settings.workspace_dir/"hello.txt").exists())
    def test_client_cannot_authorize_its_own_network_source(self):
        self.call("initialize",{})
        preview=self.call("tools/call",{"name":"preview_source","arguments":{"url":"https://example.org/"}})["result"]
        record=json.loads(preview["content"][0]["text"])
        self.assertEqual(self.engine.store.one("SELECT count(*) n FROM sources")["n"],0)
        blocked=self.call("tools/call",{"name":"execute_approved","arguments":{"approval_id":record["id"]}})["result"]
        self.assertTrue(blocked["isError"])
        self.engine.decide(record["id"],True)
        executed=self.call("tools/call",{"name":"execute_approved","arguments":{"approval_id":record["id"]}})["result"]
        self.assertFalse(executed["isError"])
        self.assertEqual(self.engine.store.one("SELECT count(*) n FROM sources")["n"],1)
    def test_stdio_is_real_json_rpc_without_extra_stdout(self):
        messages=[dict(jsonrpc="2.0",id=1,method="initialize",params={"protocolVersion":"2024-11-05"}),
                  dict(jsonrpc="2.0",method="notifications/initialized"),
                  dict(jsonrpc="2.0",id=2,method="tools/list"),dict(jsonrpc="2.0",id=3,method="tools/call",params={"name":"health","arguments":{}})]
        env={**os.environ,"DANI_DATA_DIR":self.tmp.name}
        result=subprocess.run([sys.executable,"-m","danidin","mcp"],input="".join(json.dumps(m)+"\n" for m in messages),
                              text=True,capture_output=True,timeout=15,env=env)
        self.assertEqual(result.returncode,0,result.stderr)
        lines=[json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual([x["id"] for x in lines],[1,2,3])
        self.assertFalse(lines[-1]["result"]["isError"])


if __name__=="__main__": unittest.main()
