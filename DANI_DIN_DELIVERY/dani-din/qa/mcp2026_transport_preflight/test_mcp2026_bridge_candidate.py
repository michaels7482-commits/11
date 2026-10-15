"""Isolated unit QA for MCP stateless V101 bridge; no HTTP, devices or live secrets."""
import hashlib,json,unittest
from pathlib import Path
from mcp2026_bridge_candidate import route,READ_ONLY,CLIENT_INFO_KEY,VERSION

HERE=Path(__file__).resolve().parent
class TransportTests(unittest.TestCase):
    def setUp(self):
        self.events=[]
        self.header={"Mcp-Protocol-Version":VERSION,"Mcp-Method":"tools/list"}
        self.meta={CLIENT_INFO_KEY:{"name":"pinocchio-qa","version":"1.0"}}
        self.catalog=[{"name":n,"description":"read only"} for n in sorted(READ_ONLY)]+[
          {"name":"execute_approved"},{"name":"dispatch_work"}]
    def handle(self,name,args):
        self.events.append((name,args))
        return {"ok":True,"name":name}
    def req(self,method="tools/list",params=None):
        return {"jsonrpc":"2.0","id":42,"method":method,
                "params":dict(params or {},_meta=self.meta)}
    def go(self,p=None,h=None,auth=True):
        return route(h or self.header,p or self.req(),authorized=auth,
                     tools=self.catalog,read_tool=self.handle)
    def test_read_catalog_only(self):
        val=self.go()["result"]
        self.assertEqual(sorted(x["name"] for x in val["tools"]),sorted(READ_ONLY))
        self.assertNotIn("dispatch_work",str(val))
    def test_discover_no_session(self):
        v=self.go(self.req("server/discover"),{**self.header,"Mcp-Method":"server/discover"})
        self.assertEqual(v["result"]["protocolVersion"],VERSION)
    def test_read_only_call(self):
        p=self.req("tools/call",{"name":"manager_status","arguments":{}})
        h={**self.header,"Mcp-Method":"tools/call","Mcp-Name":"manager_status"}
        self.assertNotIn("error",self.go(p,h))
        self.assertEqual(self.events,[("manager_status",{})])
    def test_mutation_never_invoked(self):
        for tool in ("dispatch_work","execute_approved","preview_write","ask"):
            with self.subTest(tool=tool):
                p=self.req("tools/call",{"name":tool,"arguments":{}})
                h={**self.header,"Mcp-Method":"tools/call","Mcp-Name":tool}
                self.assertIn("error",self.go(p,h))
        self.assertFalse(self.events)
    def test_invalid_credentials_denied(self):
        with self.assertRaises(PermissionError):self.go(auth=False)
        with self.assertRaises(PermissionError):self.go(auth=None)
    def test_foreign_origin_denied(self):
        self.assertIn("error",self.go(h=self.header|{"Origin":"https://other.invalid"}))
    def test_legacy_session_denied(self):
        self.assertIn("error",self.go(h=self.header|{"Mcp-Session-Id":"forged"}))
    def test_wrong_protocol_denied(self):
        self.assertIn("error",self.go(h=self.header|{"Mcp-Protocol-Version":"2025-11-25"}))
    def test_method_header_body_mismatch(self):
        self.assertIn("error",self.go(p=self.req("server/discover")))
    def test_missing_client_info_denied(self):
        self.assertIn("error",self.go(p={"jsonrpc":"2.0","id":42,"method":"tools/list","params":{}}))
    def test_invalid_tool_name_header_denied(self):
        p=self.req("tools/call",{"name":"health","arguments":{}})
        h={**self.header,"Mcp-Method":"tools/call","Mcp-Name":"manager_status"}
        self.assertIn("error",self.go(p,h))
        self.assertFalse(self.events)
    def test_unknown_tool_denied(self):
        p=self.req("tools/call",{"name":"system_root","arguments":{}})
        h={**self.header,"Mcp-Method":"tools/call","Mcp-Name":"system_root"}
        self.assertIn("error",self.go(p,h))
    def test_bad_params_denied(self):
        p=self.req("tools/call",{"name":"health","arguments":[]})
        h={**self.header,"Mcp-Method":"tools/call","Mcp-Name":"health"}
        self.assertIn("error",self.go(p,h))
    def test_missing_id_denied(self):
        p=self.req()
        p.pop("id")
        self.assertIn("error",self.go(p))
    def test_unsupported_method_denied(self):
        self.assertIn("error",self.go(self.req("resources/list"),{**self.header,"Mcp-Method":"resources/list"}))
    def test_reader_exception_no_secret_echo(self):
        def fail(*a):raise RuntimeError("private-key-NEVER-PRINT")
        p=self.req("tools/call",{"name":"health","arguments":{}})
        h={**self.header,"Mcp-Method":"tools/call","Mcp-Name":"health"}
        out=route(h,p,authorized=True,tools=self.catalog,read_tool=fail)
        self.assertNotIn("private-key",str(out))
    def test_deterministic_tool_order(self):
        first=self.go()
        second=self.go()
        self.assertEqual(first,second)

if __name__=="__main__":
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(TransportTests)
    ids=[case.id() for case in suite]
    result=unittest.TextTestRunner(verbosity=1).run(suite)
    src=HERE/"mcp2026_bridge_candidate.py"
    ok=result.wasSuccessful() and len(ids)==len(set(ids))==result.testsRun
    result_data={"QA_unique_tests":len(set(ids)),"run":result.testsRun,
      "failures":len(result.failures),"errors":len(result.errors),"qa_pass":ok,
      "role":"ISOLATED_COMPAT_CANDIDATE_NOT_LIVE",
      "candidate_sha256":hashlib.sha256(src.read_bytes()).hexdigest(),
      "test_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
      "no_live_gateway_changes":True,
      "not_live_autonomy_proof":True}
    out=HERE/"mcp2026_bridge_QA_receipt.json"
    out.write_text(json.dumps(result_data,indent=2,ensure_ascii=False,sort_keys=True)+"\n",encoding="utf8")
    assert json.loads(out.read_text(encoding="utf8"))==result_data
    print(json.dumps({"QA_PASS":ok,"UNIQUE":len(set(ids)),
                       "CANDIDATE_SHA":result_data["candidate_sha256"],
                       "RECEIPT_SHA":hashlib.sha256(out.read_bytes()).hexdigest()}))
    raise SystemExit(0 if ok else 2)
