#!/usr/bin/env python3
"""One entry point for an authorized ZIP setup in a shell-capable assistant."""
from __future__ import annotations
import argparse,csv,hashlib,json,os,platform,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def import_inputs(engine, directory):
    results=[]
    for path in sorted(directory.iterdir()) if directory.is_dir() else []:
        if not path.is_file() or path.is_symlink() or path.stat().st_size>20_000_000: continue
        if path.suffix.lower()=='.xlsx':
            try: results.append({'file':path.name,**engine.intake.import_workbook(path)})
            except (ValueError, OSError) as exc:
                results.append({'file':path.name,'status':'SOURCE_IMPORT_PENDING','error_type':type(exc).__name__,'execution_authorized':False})
        elif path.suffix.lower() in {'.csv','.txt'}:
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            if path.suffix=='.csv':
                with path.open(encoding='utf-8-sig',newline='') as stream:
                    rows=list(csv.DictReader(stream))
                values=[(str(r.get('כותרת') or r.get('title') or '').strip(),r) for r in rows]
            else: values=[(line.strip(),{}) for line in path.read_text(encoding='utf-8-sig').splitlines()]
            added=replayed=0
            for number,(text,fields) in enumerate(values,1):
                if not text:continue
                result=engine.intake.ingest(text[:40000],'uploaded:'+digest,'row:'+str(number),source_kind='source',
                    provenance={'filename':path.name,'row':number,'sha256':digest,'source_fields':fields,
                                'source_claim_status':'UNVERIFIED_SOURCE_CLAIM'})
                replayed+=int(result['replayed']);added+=1
            results.append({'file':path.name,'rows':added,'replayed':replayed,'execution_authorized':False})
    return results

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir',type=Path,default=ROOT.parent/'dani-din-private-data')
    parser.add_argument('--wheelhouse',type=Path)
    parser.add_argument('--offline',action='store_true')
    parser.add_argument('--skip-install',action='store_true')
    parser.add_argument('--source-dir',type=Path,default=ROOT/'bundle_inputs')
    args=parser.parse_args()
    if sys.version_info<(3,12):parser.error('Python 3.12+ is required')
    data=args.data_dir.expanduser().resolve();data.mkdir(parents=True,exist_ok=True)
    env={**os.environ,'DANI_DATA_DIR':str(data),'DANI_MODELS':'','DANI_EMBEDDING_MODEL':'','PYTHONUTF8':'1'}
    python=ROOT/'.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
    if not args.skip_install:
        bundled=ROOT/'wheelhouse'/('windows-cp312-amd64' if os.name=='nt' else 'linux-cp312-x86_64')
        wheels=args.wheelhouse or (bundled if bundled.is_dir() and sys.version_info[:2]==(3,12) and platform.machine().lower() in {'amd64','x86_64'} else None)
        if args.offline and wheels is None: parser.error('No matching offline wheelhouse; specify --wheelhouse or permit network')
        command=[sys.executable,str(ROOT/'scripts/bootstrap.py'),'--skip-init']
        command+=['--wheelhouse',str(wheels)] if wheels else ['--allow-network']
        subprocess.run(command,cwd=ROOT,env=env,check=True)
    # Re-enter with the installed interpreter, avoiding dependence on the host's packages.
    if Path(sys.executable).absolute()!=python.absolute():
        subprocess.run([str(python),str(Path(__file__).resolve()),'--skip-install','--data-dir',str(data),
                        '--source-dir',str(args.source_dir.resolve())],cwd=ROOT,env=env,check=True)
        return 0
    sys.path.insert(0,str(ROOT))
    from danidin.config import Settings
    from danidin.storage import Store
    from danidin.engine import Engine
    settings=Settings.from_env();settings.data_dir=data
    engine=Engine(Store(settings),settings);engine.marathon.install_loops()
    imports=import_inputs(engine,args.source_dir)
    engine.intake.poll_inbox()
    checks={'events':engine.store.verify_events()['ok'],'evidence':engine.store.verify_evidence()['ok']}
    with engine.store.connect() as c:checks['database']=c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    if not all(checks.values()):raise RuntimeError('Post-install integrity check failed')
    report={'status':'LOCAL_SETUP_PASS','platform':sys.platform,'version':'101.0.7','data_dir':str(data),
            'checks':checks,'imports':imports,'manager':engine.marathon.status(),
            'remote_device_connection':'NOT_CONFIGURED','windows_execution_verified':sys.platform=='win32',
            'chatgpt_local_access':'Requires a configured authorized local connector; ZIP upload alone is not a connection'}
    (data/'SETUP_RECEIPT.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'status':report['status'],'receipt':str(data/'SETUP_RECEIPT.json'),'imported_files':len(imports)},ensure_ascii=False))
    return 0
if __name__=='__main__':
    try:raise SystemExit(main())
    except (OSError,ValueError,RuntimeError,subprocess.CalledProcessError) as exc:
        print('SETUP_FAILED: '+type(exc).__name__+': '+str(exc)[:300],file=sys.stderr);raise SystemExit(1)
