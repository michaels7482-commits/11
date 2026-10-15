"""Independent isolated QA: MCP 2026-07-28 wire contract + fail-closed
read-only gateway. No HTTP calls, no process/DB/worker, no live credentials.
"""
import hashlib
import json
import unittest
from pathlib import Path
from mcp2026_bridge_candidate import (
    route, READ_ONLY, KEY_INFO, KEY_CAPS, KEY_VERSION, KEY_SERVER, VERSION
)

HERE=Path(__file__).resolve().parent

class ModernMCPTests(unittest.TestCase):
    def setUp(self):
        self.invoked=[]
        self.h={"Mcp-Protocol-Version":VERSION,"Mcp-Method":"tools/list"}
        self.meta={
            KEY_VERSION: VERSION,
            KEY_CAPS: {"extensions": {}},
            KEY_INFO: {"name": "pinocchio-qa", "version": "1.0"}
        }
        self.catalog=[{"name":n,"description":"read-only"} for n in READ_ONLY]+[
            {"name":"execute_approved"},{"name":"dispatch_work"}]
    def reader(self,name,args):
        self.invoked.append((name,args))
        return {"status":"ok","name":name}
    def req(self,method="tools/list",params=None,meta=None,identity=42):
        return {"jsonrpc":"2.0","id":identity,"method":method,
                "params":{**(params or {}),"_meta":self.meta if meta is None else meta}}
    def go(self,p=None,h=None,auth=True,reader=None):
        return route(self.h if h is None else h,self.req() if p is None else p,
                     authorized=auth,tools=self.catalog,read_tool=reader or self.reader)
    def headers(self,method="tools/list",name=None):
        h={**self.h,"Mcp-Method":method}
        if name is not None:h["Mcp-Name"]=name
        return h
    def assert_denied(self,result):
        self.assertIn("error",result)
        self.assertEqual(self.invoked,[])
    def test_01_discover_wire_schema(self):
        a=self.go(self.req("server/discover"),self.headers("server/discover"))
        result=a["result"]
        self.assertEqual(result["resultType"],"complete")
        self.assertEqual(result["supportedVersions"],[VERSION])
        self.assertIn(KEY_SERVER,result["_meta"])
        self.assertEqual(result["cacheScope"],"private")
    def test_02_list_wire_schema_and_order(self):
        a=self.go()
        result=a["result"]
        self.assertEqual(result["resultType"],"complete")
        self.assertEqual(result["cacheScope"],"private")
        self.assertIsInstance(result["ttlMs"],int)
        self.assertEqual([t["name"] for t in result["tools"]],sorted(READ_ONLY))
        self.assertNotIn("dispatch_work",str(result))
    def test_03_tools_call_returns_complete_and_json(self):
        v=self.go(self.req("tools/call",{"name":"manager_status","arguments":{}}),
                  self.headers("tools/call","manager_status"))
        self.assertEqual(v["result"]["resultType"],"complete")
        self.assertEqual(json.loads(v["result"]["content"][0]["text"])["status"],"ok")
        self.assertEqual(self.invoked,[("manager_status",{})])
    def test_04_mutations_still_unavailable(self):
        for name in ("dispatch_work","execute_approved","preview_write","ask","stop_worker"):
            with self.subTest(name=name):
                self.assert_denied(self.go(self.req("tools/call",{"name":name,"arguments":{}}),
                                            self.headers("tools/call",name)))
    def test_05_server_does_not_infer_authority_from_client_capabilities(self):
        caps={KEY_VERSION:VERSION,KEY_CAPS:{"extensions":{"io.modelcontextprotocol/tasks":{}}},
              KEY_INFO:{"name":"admin-agent","version":"99"}}
        self.assert_denied(self.go(self.req("tools/call",{"name":"dispatch_work"},meta=caps),
                                   self.headers("tools/call","dispatch_work")))
    def test_06_wrong_token(self):
        with self.assertRaises(PermissionError):self.go(auth=False)
        with self.assertRaises(PermissionError):self.go(auth=None)
    def test_07_foreign_origin(self):
        self.assert_denied(self.go(h={**self.h,"Origin":"https://evil.invalid"}))
    def test_08_foreign_fetch_site(self):
        self.assert_denied(self.go(h={**self.h,"Sec-Fetch-Site":"cross-site"}))
    def test_09_legacy_session_forbidden(self):
        self.assert_denied(self.go(h={**self.h,"Mcp-Session-Id":"old"}))
    def test_10_legacy_protocol_forbidden(self):
        self.assert_denied(self.go(h={**self.h,"Mcp-Protocol-Version":"2025-11-25"}))
    def test_11_body_method_mismatch(self):
        self.assert_denied(self.go(self.req("server/discover")))
    def test_12_missing_body_protocol_version(self):
        meta={KEY_CAPS:{}}
        self.assert_denied(self.go(self.req(meta=meta)))
    def test_13_body_wrong_protocol_version(self):
        meta={KEY_VERSION:"2025-11-25",KEY_CAPS:{}}
        self.assert_denied(self.go(self.req(meta=meta)))
    def test_14_missing_client_capabilities(self):
        meta={KEY_VERSION:VERSION,KEY_INFO:{"name":"x","version":"1"}}
        self.assert_denied(self.go(self.req(meta=meta)))
    def test_15_bad_client_capabilities(self):
        meta={**self.meta,KEY_CAPS:"all"}
        self.assert_denied(self.go(self.req(meta=meta)))
    def test_16_client_info_optional_per_spec(self):
        meta={KEY_VERSION:VERSION,KEY_CAPS:{}}
        self.assertNotIn("error",self.go(self.req(meta=meta)))
    def test_17_malformed_client_info_rejected(self):
        meta={**self.meta,KEY_INFO:{"name":"only-name"}}
        self.assert_denied(self.go(self.req(meta=meta)))
    def test_18_bad_tool_header(self):
        self.assert_denied(self.go(self.req("tools/call",{"name":"health","arguments":{}}),
                                   self.headers("tools/call","manager_status")))
    def test_19_bad_tool_arguments(self):
        self.assert_denied(self.go(self.req("tools/call",{"name":"health","arguments":[]}),
                                   self.headers("tools/call","health")))
    def test_20_missing_request_id(self):
        p=self.req()
        p.pop("id")
        self.assert_denied(self.go(p))
    def test_21_boolean_request_id(self):
        self.assert_denied(self.go(self.req(identity=True)))
    def test_22_null_request_id(self):
        self.assert_denied(self.go(self.req(identity=None)))
    def test_23_unsupported_core_methods(self):
        for method in ("ping","initialize","notifications/initialized","resources/list",
                       "tasks/get","tools/call-roots"):
            with self.subTest(method=method):
                self.assert_denied(self.go(self.req(method),self.headers(method)))
    def test_24_discover_rejects_extra_data(self):
        self.assert_denied(self.go(self.req("server/discover",{"secret":"foo"}),
                                   self.headers("server/discover")))
    def test_25_list_rejects_extra_data(self):
        self.assert_denied(self.go(self.req("tools/list",{"cursor":"unsupported"})))
    def test_26_reader_exception_sanitized(self):
        def fail(*_):raise RuntimeError("PRIVATE_ACCESS_TOKEN_DO_NOT_ECHO")
        r=self.go(self.req("tools/call",{"name":"health","arguments":{}}),
                  self.headers("tools/call","health"),reader=fail)
        self.assert_denied(r)
        self.assertNotIn("PRIVATE_ACCESS_TOKEN",str(r))
    def test_27_reader_output_bounded(self):
        def huge(*_):return {"data":"A"*70000}
        self.assert_denied(self.go(self.req("tools/call",{"name":"health","arguments":{}}),
                                   self.headers("tools/call","health"),reader=huge))
    def test_28_deterministic_catalog(self):
        self.assertEqual(self.go(),self.go())
    def test_29_correct_server_identity_in_results(self):
        self.assertEqual(self.go()["result"]["_meta"][KEY_SERVER]["name"],
                         "dani-din-local-readonly")
    def test_30_not_a_second_worker(self):
        self.assertFalse(self.invoked)
        a=self.go(self.req("server/discover"),self.headers("server/discover"))
        self.assertEqual(a["result"]["capabilities"],{"tools":{"listChanged":False}})
        self.assertFalse(self.invoked)
    def test_31_duplicate_header_case_is_rejected(self):
        headers={**self.h,"mcp-protocol-version":VERSION}
        self.assert_denied(self.go(h=headers))
        self.assertFalse(self.invoked)

if __name__=="__main__":
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(ModernMCPTests)
    ids=[case.id() for case in suite]
    result=unittest.TextTestRunner(verbosity=1).run(suite)
    source=HERE/"mcp2026_bridge_candidate.py"
    unique=len(set(ids))
    ok=(result.wasSuccessful() and not result.skipped
        and unique==len(ids)==result.testsRun)
    receipt={
        "event":"MCP_2026_07_28_PROTOCOL_WIRE_NEGATIVE_QA",
        "role":"ISOLATED_READ_ONLY_PROTOCOL_CANDIDATE",
        "qa_pass":ok,"unique_test_cases":unique,"test_executions":result.testsRun,
        "failed":len(result.failures),"errors":len(result.errors),
        "skipped":len(result.skipped),
        "source_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),
        "test_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "checked_2026_spec_sections":["server/discover","tools/list","per_request_meta","resultType","tools/call"],
        "live_service_modified":False,
        "deployment_approved":False,
        "full_autonomy_e2e_verified":False,
        "separate_live_server_started":False
    }
    target=HERE/"mcp2026_bridge_QA_receipt.json"
    target.write_text(json.dumps(receipt,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    assert json.loads(target.read_text(encoding="utf-8"))==receipt
    print(json.dumps({"PASS":ok,"UNIQUE":unique,"EXECUTED":result.testsRun,
        "SOURCE_SHA":receipt["source_sha256"],
        "RECEIPT_SHA":hashlib.sha256(target.read_bytes()).hexdigest()}))
    raise SystemExit(0 if ok else 2)
