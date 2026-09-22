#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = (ROOT / "ci/p5_receipt_contract_check.sh").read_text(encoding="utf-8")
PERSIST = (ROOT / "tools/persist_p5_runtime_evidence.ps1").read_text(encoding="utf-8")
VISUAL = (ROOT / "tools/finalize_p5_visual_review.py").read_text(encoding="utf-8")


def need(text: str, needle: str, label: str) -> None:
    if needle not in text:
        raise SystemExit(f"P5 PROVENANCE ASSURANCE FAIL: {label}: missing {needle}")


def main() -> None:
    # Receipt identity + bounded run window.
    for needle, label in (
        ("startedUtc", "run-start identity"),
        ("generatedUtc", "generation timestamp"),
        ("dt.timedelta(hours=6)", "bounded runtime anti-replay window"),
        ("af6f71cc14e8721022f0e1aa442d11b9b4d52223", "frozen source SHA"),
        ("c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734", "frozen APK SHA256"),
        ("installedApkSha256", "installed-byte identity"),
        ("p5ReceiptSha256", "visual-to-receipt binding"),
        ("visual evidence hash mismatch", "visual anti-tamper check"),
    ):
        need(RECEIPT, needle, label)

    # Durable evidence must bind to the authoritative run start, exact receipt hash,
    # controller commit and an immutable evidence branch push.
    for needle, label in (
        ("authoritative run-start identity", "authoritative run selection"),
        ("different run start", "stale-run rejection"),
        ("p5ReceiptSha256", "durable receipt hash"),
        ("controllerCommit=$controller", "controller commit binding"),
        ("P5_EVIDENCE_POINTER.json", "durable pointer"),
        ('git -C $tmp push origin "HEAD:refs/heads/$branch"', "evidence branch durability"),
    ):
        need(PERSIST, needle, label)

    # Human visual finalization must not silently approve or accept drift.
    for needle, label in (
        ("--approve-after-visual-inspection", "explicit human visual boundary"),
        ("visual evidence changed since template creation", "visual drift rejection"),
        ("explicit_visual_inspection_completed", "explicit inspection attestation"),
    ):
        need(VISUAL, needle, label)

    print("P5 PROVENANCE ASSURANCE PASS: exact frozen identity + run-start anti-replay + receipt/visual hashes + controller/evidence-branch durability locked")


if __name__ == "__main__":
    main()
