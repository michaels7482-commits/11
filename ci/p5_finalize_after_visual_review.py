#!/usr/bin/env python3
"""Finalize P5 only after a hash-bound visual review of the exact emulator evidence."""
from __future__ import annotations
import hashlib
import json
import re
import sys
from pathlib import Path

HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
VISUAL_FILES = ("p5-final.png", "p5-final.xml", "p5-fallback.png", "p5-fallback.xml")
CRITERIA = (
    "noTextClipping",
    "noTextOverlap",
    "noHiddenPrimaryActions",
    "trafficLightButtonsVisible",
    "rtlHebrewReadable",
    "darkModeUsable",
    "fallbackComposerReadable",
)

def fail(msg: str) -> "None":
    raise SystemExit(f"P5_VISUAL_FINALIZE_FAIL: {msg}")

def load(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"cannot read JSON {path}: {exc}")
    if not isinstance(value, dict):
        fail(f"JSON root must be object: {path}")
    return value

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

if len(sys.argv) != 5:
    fail("usage: p5_finalize_after_visual_review.py <provisional-receipt> <visual-review.json> <evidence-dir> <final-receipt>")

provisional_path, review_path, evidence_dir, output_path = map(Path, sys.argv[1:])
r = load(provisional_path)
review = load(review_path)

if r.get("schemaVersion") != 1 or r.get("kind") != "SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT":
    fail("provisional receipt has unexpected schema/kind")
if r.get("result") != "PASS" or r.get("p5Pass") is not True:
    fail("technical harness did not reach its provisional PASS")
if r.get("deviceClass") != "EMULATOR":
    fail("P5 evidence is not from an emulator")
source = r.get("sourceSha")
apk = r.get("apkSha256")
if not isinstance(source, str) or HEX40.fullmatch(source) is None:
    fail("sourceSha missing/invalid")
if not isinstance(apk, str) or HEX64.fullmatch(apk) is None:
    fail("apkSha256 missing/invalid")
if r.get("p4ApkSha256") != apk or r.get("installedApkSha256") != apk:
    fail("promoted/P4/installed APK hashes are not identical")
checks = r.get("checks")
if not isinstance(checks, dict) or checks.get("realSmsSent") is not False:
    fail("technical receipt checks missing or realSmsSent is not false")

if review.get("schemaVersion") != 1 or review.get("kind") != "SOS_P5_VISUAL_REVIEW":
    fail("visual review has unexpected schema/kind")
if review.get("result") != "PASS":
    fail("visual review result is not PASS")
if review.get("sourceSha") != source or review.get("apkSha256") != apk:
    fail("visual review is not bound to the same source/APK")
criteria = review.get("criteria")
if not isinstance(criteria, dict):
    fail("visual review criteria missing")
for key in CRITERIA:
    if criteria.get(key) is not True:
        fail(f"visual criterion not explicitly true: {key}")

review_evidence = review.get("visualEvidence")
if not isinstance(review_evidence, dict):
    fail("visual review evidence map missing")
actual = {}
for name in VISUAL_FILES:
    path = evidence_dir / name
    if not path.is_file() or path.stat().st_size == 0:
        fail(f"visual evidence missing/empty: {name}")
    digest = sha256(path)
    actual[name] = digest
    if review_evidence.get(name) != digest:
        fail(f"visual review hash mismatch: {name}")

review_sha = sha256(review_path)
final = json.loads(json.dumps(r))
final["visualEvidence"] = actual
final["visualReviewSha256"] = review_sha
final["checks"]["accessibilityLargeDark"] = "PASS"
final["checks"]["visualReviewBound"] = "PASS"
final["p6Eligible"] = True
final["result"] = "PASS"
final["p5Pass"] = True

output_path.parent.mkdir(parents=True, exist_ok=True)
output_path.write_text(json.dumps(final, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
print(f"P5_VISUAL_FINALIZE_PASS source_sha={source} apk_sha256={apk} review_sha256={review_sha} output={output_path}")
