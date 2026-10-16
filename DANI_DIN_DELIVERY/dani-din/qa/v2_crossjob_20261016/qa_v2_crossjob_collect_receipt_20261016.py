"""Generate bounded test evidence for an isolated pinned QA candidate, no LIVE actions."""
import hashlib, json, os, pathlib, subprocess, sys, datetime
HERE=pathlib.Path(__file__).resolve().parent
p_original=HERE/"receipt_authority_v2.py"
p_candidate=HERE/"receipt_authority_v2_crossjob_candidate_20261016.py"
p_six=HERE/"qa_v2_event_job_identity_negative_20261016.py"
p_45=HERE/"qa_v2_crossjob_regression_runner_20261016.py"
p_builder=HERE/"qa_v2_crossjob_build_candidate_20261016.py"
p_script=pathlib.Path(__file__).resolve()
log=HERE/"OWNER_V2_CROSSJOB_QA_51_NATIVE_20261016.log"
out=HERE/"OWNER_V2_CROSSJOB_QA_51_RECEIPT_20261016.json"
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
expected_orig="a717e2906bf41b40ff3ee6cd4c2d7f3b1a5b8c960e62c2f51cc8fced3df70e85"
expected_new="968ff651defb3c8ece7b1984b2b608c6d52fb2a0df4aa1b0a6f70e7e8fbc004d"
if sha(p_original)!=expected_orig or sha(p_candidate)!=expected_new:
    raise SystemExit("STOP: original or QA candidate SHA changed")
if log.exists() or out.exists():
    raise SystemExit("STOP: output already exists; never overwrite receipt")
env=os.environ.copy()
env["V101_QA_MODULE_PATH"]=str(p_candidate)
env["V101_QA_SOURCE_SHA256"]=expected_new
results=[]
for label,path,max_seconds in (("job_identity_6",p_six,20),("regressions_45",p_45,40)):
    result=subprocess.run([sys.executable,"-B",str(path)],cwd=str(HERE),
                          env=env,capture_output=True,text=True,timeout=max_seconds)
    results.append((label,result.returncode,result.stdout,result.stderr))
    if sha(p_candidate)!=expected_new:
        raise SystemExit("STOP: candidate changed during test")
pass6="Ran 6 tests" in (results[0][2]+results[0][3]) and "OK" in (results[0][2]+results[0][3])
pass45="Ran 45 tests" in (results[1][2]+results[1][3]) and "REGRESSION_RESULT=" in (results[1][2]+results[1][3])
logs=[]
for label,rc,stdout,stderr in results:
    logs.append("=== "+label+" | native_exit="+str(rc)+" ===\n"+stdout+"\n"+stderr)
log.write_text("\n".join(logs),encoding="utf-8")
good=bool(results[0][1]==0 and pass6 and results[1][1]==0 and pass45)
receipt={
    "timestamp_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "machine":"MICHAEL-LAPTOP",
    "scope":"TEMP_SQLITE_QA_CANDIDATE_ONLY",
    "status":"51_UNIQUE_TESTS_PASS_ISOLATED" if good else "QA_RED",
    "release_gate":"BLOCKED_LIVE_INTEGRATION_UNVERIFIED",
    "source_original_sha256":sha(p_original),
    "qa_patched_candidate_sha256":sha(p_candidate),
    "files_sha256":{p.name:sha(p) for p in (p_six,p_45,p_builder,p_script)},
    "evidence_log_sha256":sha(log),
    "test_suites":[{"name":label,"native_exit":rc} for label,rc,_,_ in results],
    "unique_tests":51,
    "qa_6_job_identity_pass":pass6,
    "qa_45_regression_pass":pass45,
    "live_changed":False,
    "pending":["signed canonical issuer integration","real native event hash authenticity",
               "verifier protocol allowlist","bounded verifier timeout and rollback",
               "ENGINE sole writer lease/rollback","independent review","nonfixture E2E"]
}
out.write_text(json.dumps(receipt,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
print("QA_CANDIDATE="+str(p_candidate))
print("QA_CANDIDATE_SHA="+sha(p_candidate))
print("QA_RECEIPT="+str(out))
print("QA_RECEIPT_SHA="+sha(out))
print("QA_LOG="+str(log))
print("QA_LOG_SHA="+sha(log))
print("NATIVE_EXITS="+str(results[0][1])+","+str(results[1][1]))
print("RESULT="+receipt["status"])
sys.exit(0 if good else 2)
