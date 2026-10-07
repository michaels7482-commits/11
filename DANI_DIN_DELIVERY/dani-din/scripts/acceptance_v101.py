#!/usr/bin/env python3
"""Execute exactly the 30 V101 contract scenarios and persist individual results."""
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import sys
import time
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'tests'))


class EvidenceResult(unittest.TextTestResult):
    def __init__(self,*args,**kwargs):super().__init__(*args,**kwargs);self.scenarios=[];self.started={}
    def startTest(self,test):self.started[test.id()]=time.monotonic();super().startTest(test)
    def record(self,test,status,detail=None):
        self.scenarios.append({'scenario':test.id(),'status':status,'seconds':round(time.monotonic()-self.started[test.id()],4),'detail':detail})
    def addSuccess(self,test):super().addSuccess(test);self.record(test,'PASS')
    def addFailure(self,test,error):super().addFailure(test,error);self.record(test,'FAIL',self._exc_info_to_string(error,test))
    def addError(self,test,error):super().addError(test,error);self.record(test,'ERROR',self._exc_info_to_string(error,test))
    def addSkip(self,test,reason):super().addSkip(test,reason);self.record(test,'SKIP',reason)


def main():
    suite=unittest.defaultTestLoader.loadTestsFromName('test_v101_acceptance.V101Acceptance')
    if suite.countTestCases()!=30:raise RuntimeError('Acceptance contract requires exactly 30 executed scenarios')
    result=unittest.TextTestRunner(verbosity=2,resultclass=EvidenceResult).run(suite)
    report={'generated_at':datetime.now(timezone.utc).isoformat(),'status':'PASS' if result.wasSuccessful() and not result.skipped and result.testsRun==30 else 'FAIL',
            'executed':result.testsRun,'passed':sum(s['status']=='PASS' for s in result.scenarios),'skipped':len(result.skipped),
            'scenarios':result.scenarios,'scope':'Real local code execution; provider failover/council fixtures are isolated protocol simulations, not live model certification',
            'test_source_sha256':hashlib.sha256((ROOT/'tests/test_v101_acceptance.py').read_bytes()).hexdigest()}
    destination=ROOT/'artifacts/acceptance_v101.json';destination.parent.mkdir(exist_ok=True)
    destination.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':report['status'],'executed':report['executed'],'passed':report['passed'],'report':str(destination)}))
    return 0 if report['status']=='PASS' else 1


if __name__=='__main__':raise SystemExit(main())
