#!/usr/bin/env python3
import importlib.util
from pathlib import Path

p=Path(__file__).with_name("validate_sos_release_truth.py")
spec=importlib.util.spec_from_file_location("v",p); v=importlib.util.module_from_spec(spec); spec.loader.exec_module(v)
S=v.EXPECTED_SOURCE; A=v.EXPECTED_APK
base={"sourceSha":S,"apkSha256":A}
cases=[
 ("incidental PASS", {**base,"note":"PASS"}, False),
 ("partial pass", {**base,"status":"PARTIAL_PASS"}, False),
 ("precondition", {**base,"verdict":"PRECONDITION_PASS"}, False),
 ("pending", {**base,"status":"PENDING","note":"PASS"}, False),
 ("explicit final pass", {**base,"status":"FINAL_PASS"}, True),
]
failed=[]
for name,obj,expected in cases:
    got,_=v.explicit_final_pass(obj)
    if got != expected: failed.append((name,got,expected))
if failed:
    raise SystemExit("FAIL:"+repr(failed))
print("PASS: release-truth negative regression matrix")
