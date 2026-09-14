#!/usr/bin/env python3
import argparse
import hashlib
import json
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

MAX_FILES = 500
MAX_MEMBER_BYTES = 1024 * 1024 * 1024
MAX_TOTAL_BYTES = 2 * 1024 * 1024 * 1024


def fail(message: str) -> None:
    print(f"P4_ZIP_VERIFY_FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_extract(archive: Path, dest: Path) -> None:
    try:
        zf = zipfile.ZipFile(archive, "r")
    except zipfile.BadZipFile as exc:
        fail(f"invalid ZIP: {exc}")
    with zf:
        infos = zf.infolist()
        if not infos or len(infos) > MAX_FILES:
            fail(f"unexpected member count: {len(infos)}")
        total = 0
        for info in infos:
            name = info.filename.replace("\\", "/")
            pp = PurePosixPath(name)
            if pp.is_absolute() or ".." in pp.parts or not pp.parts:
                fail(f"unsafe ZIP path: {info.filename}")
            mode = (info.external_attr >> 16) & 0xFFFF
            if stat.S_ISLNK(mode):
                fail(f"symlink entry forbidden: {info.filename}")
            if info.file_size < 0 or info.file_size > MAX_MEMBER_BYTES:
                fail(f"member too large: {info.filename}")
            total += info.file_size
            if total > MAX_TOTAL_BYTES:
                fail("archive uncompressed size exceeds safety limit")
            target = dest.joinpath(*pp.parts)
            try:
                target.resolve().relative_to(dest.resolve())
            except ValueError:
                fail(f"ZIP extraction escaped destination: {info.filename}")
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src, target.open("wb") as out:
                while True:
                    chunk = src.read(1024 * 1024)
                    if not chunk:
                        break
                    out.write(chunk)
        bad = zf.testzip()
        if bad:
            fail(f"ZIP CRC failure: {bad}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Safe post-retrieval verifier for SOS P4 evidence ZIPs")
    ap.add_argument("archive")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--receipt", required=True)
    ap.add_argument("--verifier", default=str(Path(__file__).resolve().with_name("verify_p4_evidence.py")))
    ap.add_argument("--expected-source-sha")
    ap.add_argument("--expected-root-tree")
    args = ap.parse_args()

    archive = Path(args.archive).resolve()
    receipt = Path(args.receipt).resolve()
    verifier = Path(args.verifier).resolve()
    if not archive.is_file() or archive.stat().st_size <= 0:
        fail(f"archive missing/empty: {archive}")
    if not verifier.is_file():
        fail(f"directory verifier missing: {verifier}")
    archive_sha = sha256(archive)

    with tempfile.TemporaryDirectory(prefix="sos-p4-zip-verify-") as td:
        extract_root = Path(td)
        safe_extract(archive, extract_root)
        candidates = [p.parent for p in extract_root.rglob("ARTIFACT_VERIFICATION.json") if p.is_file()]
        unique = sorted({p.resolve() for p in candidates})
        if len(unique) != 1:
            fail(f"expected exactly one evidence root, found {len(unique)}")
        evidence = unique[0]
        receipt.parent.mkdir(parents=True, exist_ok=True)
        cmd = [sys.executable, str(verifier), str(evidence), "--repo", str(Path(args.repo).resolve()),
               "--receipt", str(receipt), "--independent-retrieval-verified"]
        if args.expected_source_sha:
            cmd.extend(["--expected-source-sha", args.expected_source_sha])
        if args.expected_root_tree:
            cmd.extend(["--expected-root-tree", args.expected_root_tree])
        proc = subprocess.run(cmd, text=True, capture_output=True)
        if proc.returncode != 0:
            sys.stderr.write(proc.stdout)
            sys.stderr.write(proc.stderr)
            fail("directory evidence verifier rejected retrieved archive")

    try:
        data = json.loads(receipt.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"independent receipt unreadable: {exc}")
    if data.get("promotionEligible") is not True or data.get("independentRetrievalVerified") is not True:
        fail("directory verifier did not produce independently eligible receipt")
    data["retrievedArchive"] = {
        "file": archive.name,
        "sha256": archive_sha,
        "bytes": archive.stat().st_size,
        "safeExtraction": "PASS",
        "readBackBoundary": "ZIP_BYTES_TO_FRESH_TEMP_DIR",
    }
    receipt.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"P4_ZIP_VERIFY_PASS archive_sha256={archive_sha} source_sha={data.get('sourceSha')} promotion_eligible=1 receipt={receipt}")


if __name__ == "__main__":
    main()
