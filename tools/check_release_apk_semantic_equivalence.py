#!/usr/bin/env python3
from __future__ import annotations
import hashlib, json, sys, zipfile
from pathlib import Path

EXPECTED_BASELINE="c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"
IGNORED_PREFIXES=("META-INF/",)
IGNORED_EXACT={"AndroidManifest.xml"}

def fail(msg):
    raise SystemExit("RELEASE_APK_EQUIVALENCE_FAIL: "+msg)

def file_sha(path:Path)->str:
    h=hashlib.sha256()
    with path.open("rb") as f:
        for c in iter(lambda:f.read(1024*1024),b""): h.update(c)
    return h.hexdigest()

def entries(path:Path)->dict[str,str]:
    out={}
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            name=info.filename
            if name.endswith("/"): continue
            if name in IGNORED_EXACT or any(name.startswith(p) for p in IGNORED_PREFIXES):
                continue
            data=z.read(info)
            out[name]=hashlib.sha256(data).hexdigest()
    return out

def main():
    if len(sys.argv) not in (3,4):
        fail("usage: check_release_apk_semantic_equivalence.py BASELINE_APK SIGNED_RELEASE_APK [receipt.json]")
    baseline=Path(sys.argv[1]).resolve()
    release=Path(sys.argv[2]).resolve()
    for label,path in (("baseline",baseline),("release",release)):
        if not path.is_file(): fail(f"{label} APK missing")
        if not zipfile.is_zipfile(path): fail(f"{label} APK is not a valid ZIP/APK")
    bsha=file_sha(baseline)
    if bsha != EXPECTED_BASELINE:
        fail(f"baseline APK hash is not canonical: {bsha}")
    b=entries(baseline); r=entries(release)
    b_native=sorted(x for x in b if x.startswith("lib/") and x.endswith(".so"))
    r_native=sorted(x for x in r if x.startswith("lib/") and x.endswith(".so"))
    if b_native or r_native:
        fail(f"native libraries require separate ELF equivalence review: baseline={b_native} release={r_native}")
    b_dex=sorted(x for x in b if x.endswith(".dex"))
    r_dex=sorted(x for x in r if x.endswith(".dex"))
    if not b_dex or b_dex != r_dex:
        fail(f"DEX set mismatch: baseline={b_dex} release={r_dex}")
    missing=sorted(set(b)-set(r))
    added=sorted(set(r)-set(b))
    changed=sorted(k for k in set(b)&set(r) if b[k]!=r[k])
    if missing or added or changed:
        detail={"missing":missing,"added":added,"changed":changed}
        fail("non-signature/non-manifest APK content differs: "+json.dumps(detail,ensure_ascii=False))
    receipt={
        "schemaVersion":1,
        "kind":"SOS_RELEASE_APK_SEMANTIC_EQUIVALENCE",
        "result":"PASS",
        "baselineApkSha256":bsha,
        "releaseApkSha256":file_sha(release),
        "ignoredDifferences":["AndroidManifest.xml","META-INF/*"],
        "comparedEntryCount":len(b),
        "dexEntries":b_dex,
        "nativeLibraries":[],
        "allComparedEntryHashesEqual":True,
    }
    out=Path(sys.argv[3]).resolve() if len(sys.argv)==4 else release.parent/"RELEASE_APK_EQUIVALENCE.json"
    out.write_text(json.dumps(receipt,ensure_ascii=False,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(f"RELEASE_APK_EQUIVALENCE_PASS compared_entries={len(b)} receipt={out}")

if __name__=="__main__":
    main()
