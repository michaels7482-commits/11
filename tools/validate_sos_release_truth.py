#!/usr/bin/env python3
import argparse, json, pathlib, sys

EXPECTED_SOURCE = "af6f71cc14e8721022f0e1aa442d11b9b4d52223"
EXPECTED_APK = "c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"

def load(path):
    if not path:
        return None
    p = pathlib.Path(path)
    if not p.exists():
        raise SystemExit(f"MISSING:{p}")
    return json.loads(p.read_text(encoding="utf-8"))

def find_value(obj, keys):
    if isinstance(obj, dict):
        for k,v in obj.items():
            if k in keys and isinstance(v, str):
                yield v
            yield from find_value(v, keys)
    elif isinstance(obj, list):
        for v in obj:
            yield from find_value(v, keys)

def identity_ok(obj):
    if obj is None:
        return False, ["missing receipt"]
    sources = set(find_value(obj, {"sourceSha","sourceSHA","source","frozenProductSourceSha"}))
    apks = set(find_value(obj, {"apkSha256","apkSHA256","apk","frozenApkSha256","installedApkSha256","installedBaseApkSha256"}))
    errs=[]
    if EXPECTED_SOURCE not in sources:
        errs.append("expected source SHA not bound")
    if EXPECTED_APK not in apks:
        errs.append("expected APK SHA256 not bound")
    bad_sources=[x for x in sources if len(x)==40 and x!=EXPECTED_SOURCE]
    bad_apks=[x for x in apks if len(x)==64 and x!=EXPECTED_APK]
    if bad_sources: errs.append("conflicting source SHA present")
    if bad_apks: errs.append("conflicting APK SHA256 present")
    return not errs, errs

def status_contains(obj, tokens):
    blob=json.dumps(obj, ensure_ascii=False).upper()
    return all(t.upper() in blob for t in tokens)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--preflight", required=True)
    ap.add_argument("--p6-receipt")
    ap.add_argument("--api36-receipt")
    ap.add_argument("--require-final", action="store_true")
    args=ap.parse_args()

    pre=load(args.preflight)
    p6=load(args.p6_receipt)
    api36=load(args.api36_receipt)

    errors=[]
    ok,e=identity_ok(pre)
    if not ok: errors += [f"preflight:{x}" for x in e]

    if p6 is not None:
        ok,e=identity_ok(p6)
        if not ok: errors += [f"p6:{x}" for x in e]
        if not status_contains(p6, ["PASS"]):
            errors.append("p6:PASS token absent")

    if api36 is not None:
        ok,e=identity_ok(api36)
        if not ok: errors += [f"api36:{x}" for x in e]
        if not status_contains(api36, ["PASS"]):
            errors.append("api36:PASS token absent")

    if args.require_final:
        if p6 is None: errors.append("p6:final receipt required")
        if api36 is None: errors.append("api36:final receipt required")

    result={
      "kind":"SOS_RELEASE_TRUTH_VALIDATION",
      "expectedSourceSha":EXPECTED_SOURCE,
      "expectedApkSha256":EXPECTED_APK,
      "p6ReceiptPresent":p6 is not None,
      "api36ReceiptPresent":api36 is not None,
      "requireFinal":args.require_final,
      "status":"PASS" if not errors else "FAIL",
      "errors":errors,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not errors else 2

if __name__ == "__main__":
    sys.exit(main())
