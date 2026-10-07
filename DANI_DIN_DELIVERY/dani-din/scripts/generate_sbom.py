#!/usr/bin/env python3
"""Generate a CycloneDX 1.5 inventory for the locked runtime, without downloads."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import uuid
import tomllib

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory",type=Path,default=ROOT/"artifacts/dependency_inventory.json")
    parser.add_argument("--output",type=Path,default=ROOT/"artifacts/sbom.cdx.json")
    args=parser.parse_args()
    inventory=json.loads(args.inventory.read_text(encoding="utf-8"))
    components=[]
    for item in inventory["installed_distributions"]:
        if not item["locked"]: continue
        component=dict(type="library",name=item["name"],version=item["version"],
                       purl=f"pkg:pypi/{item['name'].lower().replace('_','-')}@{item['version']}")
        component["bom-ref"]=component["purl"]
        if item.get("license_expression"): component["licenses"]=[dict(expression=item["license_expression"])]
        components.append(component)
    report=dict(bomFormat="CycloneDX",specVersion="1.5",serialNumber="urn:uuid:"+str(uuid.uuid4()),version=1,
                metadata=dict(timestamp=datetime.now(timezone.utc).isoformat(),
                              component=dict(type="application",name="dani-din",version=tomllib.loads((ROOT/"pyproject.toml").read_text(encoding="utf-8"))["project"]["version"])),components=components)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(dict(components=len(components),output=str(args.output))))


if __name__=="__main__": main()
