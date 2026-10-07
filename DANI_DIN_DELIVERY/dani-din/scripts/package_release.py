#!/usr/bin/env python3
"""Package verified source and create a portable, stdlib-only extraction launcher."""
from __future__ import annotations
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
EXCLUDED={".venv","__pycache__","data",".git","dist","build","wheelhouse",".pytest_cache","artifacts"}

LAUNCHER=r'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dani Din V101: extract your local standalone engine. No credit account needed."""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

PAYLOAD = __PAYLOAD__
SHA256 = __SHA256__

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target",type=Path,default=Path("dani-din"))
    parser.add_argument("--install",action="store_true",help="Download free Python dependencies into a local venv")
    parser.add_argument("--run",action="store_true",help="Start the local owner dashboard after extraction")
    args=parser.parse_args()
    if sys.version_info<(3,12): parser.error("Python 3.12 or later is required")
    raw=base64.b85decode(PAYLOAD)
    if hashlib.sha256(raw).hexdigest()!=SHA256: raise ValueError("Embedded package checksum failed")
    root=args.target.expanduser().resolve()
    files=[]
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for item in archive.infolist():
            relative=Path(item.filename).relative_to("dani-din")
            if item.is_dir(): continue
            destination=(root/relative).resolve()
            if not destination.is_relative_to(root): raise ValueError("Invalid packaged file path")
            content=archive.read(item)
            if destination.exists() and (not destination.is_file() or destination.read_bytes()!=content):
                raise ValueError(f"Existing file differs: {relative}. Choose another --target to preserve your edits")
            files.append((destination,content))
    for destination,content in files:
        destination.parent.mkdir(parents=True,exist_ok=True)
        if not destination.exists(): destination.write_bytes(content)
    print(f"Extracted {len(files)} verified source/report files to {root}")
    print("Start guide: "+str(root/"README.md"))
    python=root/".venv"/("Scripts/python.exe" if os.name=="nt" else "bin/python")
    if args.install:
        subprocess.run([sys.executable,str(root/"scripts/bootstrap.py"),"--allow-network"],cwd=root,check=True)
    if args.run:
        if not python.is_file(): parser.error("Dependencies are absent: add --install, or use the README offline wheelhouse instructions")
        subprocess.run([str(python),str(root/"scripts/desktop_launcher.py")],cwd=root,check=True)
    return 0

if __name__=="__main__":
    try: raise SystemExit(main())
    except (OSError,ValueError,subprocess.CalledProcessError) as exc:
        print(f"Stopped: {exc}",file=sys.stderr); raise SystemExit(1)
'''


def assert_source_inventory(verified):
    from scripts.verify_release import project_files
    actual = {path.relative_to(ROOT).as_posix() for path in project_files()}
    if actual != set(verified):
        raise ValueError('Source inventory changed after verification: added=' + str(sorted(actual-set(verified))) + '; removed=' + str(sorted(set(verified)-actual)))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir",type=Path,default=ROOT.parent)
    parser.add_argument("--report",type=Path,default=ROOT/"artifacts/v101/release_report.json")
    parser.add_argument("--version",default="101.0.7")
    parser.add_argument("--package-name",default="DANI_DIN_V101_101.0.7.zip")
    parser.add_argument("--launcher-name",default="DANI_DIN_V101_START_HERE.py")
    parser.add_argument("--checksums-name",default="DANI_DIN_V101_DOWNLOADS.sha256")
    args=parser.parse_args()
    names=(args.package_name,args.launcher_name,args.checksums_name)
    for name in names:
        if Path(name).name!=name or not name or name in {".",".."} or "/" in name or "\\" in name:
            parser.error("Artifact names must be simple filenames")
    if len(set(names))!=3: parser.error("Package, launcher and checksum filenames must differ")
    report=json.loads(args.report.read_text(encoding="utf-8"))
    if report["status"]!="PASS": raise ValueError("Release verification must pass before packaging")
    if str(report.get("release"))!=args.version: raise ValueError("Verified report release must match --version")
    if not isinstance(report.get("tests_run"),int) or report["tests_run"]<=0:
        raise ValueError("Verified report must record actual executed tests")
    verified=report.get('verified_source_sha256',{})
    if not verified:raise ValueError('Release report must record the verified source hashes')
    assert_source_inventory(verified)
    for relative,digest in verified.items():
        path=(ROOT/relative).resolve()
        if not path.is_relative_to(ROOT) or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            raise ValueError('Source changed after verification: '+relative)
    output=args.output_dir.resolve(); output.mkdir(parents=True,exist_ok=True)
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for path in sorted(ROOT.rglob("*")):
            relative=path.relative_to(ROOT)
            if not path.is_file() or path.is_symlink() or any(p in EXCLUDED for p in relative.parts): continue
            if path.suffix in {".pyc",".db",".zip"} or path.name in {".env","access.token","lease.key"}: continue
            archive.write(path,"dani-din/"+relative.as_posix())
    raw=buffer.getvalue(); digest=hashlib.sha256(raw).hexdigest()
    package=output/args.package_name; package.write_bytes(raw)
    launcher=output/args.launcher_name
    launcher.write_text(LAUNCHER.replace("__PAYLOAD__",repr(base64.b85encode(raw))).replace("__SHA256__",repr(digest)),encoding="utf-8")
    checksums=output/args.checksums_name
    checksums.write_text("\n".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}" for p in (package,launcher))+"\n",encoding="ascii")
    print(json.dumps(dict(package=str(package),launcher=str(launcher),bytes=len(raw),tests=report["tests_run"],skipped=report["tests_skipped"])))


if __name__=="__main__": main()
