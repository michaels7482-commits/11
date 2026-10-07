#!/usr/bin/env python3
"""Explicit online advisory check for every pinned package using PyPI's JSON API."""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import urllib.request

from dependency_inventory import read_lock

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-network",action="store_true")
    parser.add_argument("--use-system-proxy",action="store_true",help="Use operator-configured HTTP(S) proxy for package advisories")
    parser.add_argument("--output",type=Path,default=ROOT/"artifacts"/"dependency_audit.json")
    args=parser.parse_args()
    if not args.allow_network: parser.error("Advisory retrieval requires explicit --allow-network")
    pins=read_lock(ROOT/"requirements.lock")
    def fetch(item):
        name,version=item
        url=f"https://pypi.org/pypi/{name}/{version}/json"
        try:
            request=urllib.request.Request(url,headers={"User-Agent":"DaniDinDependencyAudit/1.0"})
            opener=urllib.request.build_opener() if args.use_system_proxy else urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open(request,timeout=15) as response:
                raw=response.read(10_000_001)
            if len(raw)>10_000_000: raise ValueError("Metadata exceeds 10MB limit")
            data=json.loads(raw)
            vulnerabilities=[v for v in data.get("vulnerabilities",[]) if not v.get("withdrawn")]
            return dict(name=name,version=version,status="FINDINGS" if vulnerabilities else "NO_KNOWN_ADVISORIES",
                        vulnerabilities=vulnerabilities,source=url,response_sha256=hashlib.sha256(raw).hexdigest())
        except Exception as exc:
            return dict(name=name,version=version,status="UNKNOWN",error=f"{type(exc).__name__}: {str(exc)[:300]}",source=url)
    with ThreadPoolExecutor(max_workers=4) as pool: results=list(pool.map(fetch,sorted(pins.items())))
    unknown=sum(r["status"]=="UNKNOWN" for r in results)
    findings=sum(len(r.get("vulnerabilities",[])) for r in results)
    report=dict(generated_at=datetime.now(timezone.utc).isoformat(),source="PyPI JSON published vulnerability advisories",
                status="INCOMPLETE" if unknown else ("FINDINGS" if findings else "COMPLETE_NO_KNOWN_ADVISORIES"),
                packages=len(results),unknown=unknown,advisories=findings,results=results,
                limitation="A completed advisory check cannot prove absence of vulnerabilities.")
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k!="results"}))
    return 1 if unknown or findings else 0


if __name__=="__main__": raise SystemExit(main())
