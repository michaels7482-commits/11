#!/usr/bin/env python3
"""Install and run an independently copied checkout in a brand-new environment."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--wheelhouse',type=Path,required=True);args=parser.parse_args()
    wheelhouse=args.wheelhouse.resolve();report={'status':'FAIL','stages':[],'network_downloads':False}
    destination=ROOT/'artifacts/clean_install';destination.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='dani-clean-install-') as folder:
        target=Path(folder)/'app';target.mkdir()
        for name in ('danidin','scripts','tests'):shutil.copytree(ROOT/name,target/name,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
        for name in ('requirements.lock','requirements.in','pyproject.toml','README.md'):shutil.copyfile(ROOT/name,target/name)
        env={**os.environ,'DANI_DATA_DIR':str(Path(folder)/'data'),'DANI_MODELS':'','DANI_EMBEDDING_MODEL':'','PYTHONUTF8':'1'}
        env.pop('DANI_WORKSPACE_DIR',None);env.pop('PYTHONPATH',None)
        python=target/'.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
        commands=[('fresh_environment_install',[sys.executable,'scripts/bootstrap.py','--wheelhouse',str(wheelhouse)]),
                  ('fresh_python_dependency_check',[str(python),'-m','pip','check']),
                  ('fresh_offline_mission',[str(python),'-m','danidin','demo']),
                  ('fresh_integrity',[str(python),'-m','danidin','verify'])]
        for name,argv in commands:
            start=time.monotonic();result=subprocess.run(argv,cwd=target,env=env,capture_output=True,text=True,timeout=180)
            (destination/(name+'.txt')).write_text(result.stdout+result.stderr,encoding='utf-8')
            report['stages'].append({'name':name,'exit_code':result.returncode,'seconds':round(time.monotonic()-start,3)})
            if result.returncode:raise RuntimeError('Fresh install verification failed at '+name)
        report.update(status='PASS',python_version=sys.version,platform=sys.platform,scope='Actual brand-new venv and independent source copy; wheels target this OS/Python, not Windows certification')
    (destination/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps(report,indent=2));return 0


if __name__=='__main__':raise SystemExit(main())
