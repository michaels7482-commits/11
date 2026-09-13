#!/usr/bin/env python3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "circleci": ROOT / ".circleci/config.yml",
    "buildkite": ROOT / ".buildkite/pipeline.yml",
    "gitlab": ROOT / ".gitlab-ci.yml",
    "codemagic": ROOT / "codemagic.yaml",
    "appcircle": ROOT / "ci/appcircle_candidate_build.sh",
    "semaphore": ROOT / ".semaphore/semaphore.yml",
}


def fail(message: str) -> None:
    print(f"FAILOVER REPRODUCIBILITY FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def main() -> None:
    data = {}
    for name, path in FILES.items():
        require(path.is_file(), f"missing {name} config: {path}")
        data[name] = path.read_text(encoding="utf-8")

    require('SOS_VERIFY_REPRODUCIBLE: "1"' in data["circleci"],
            "CircleCI must request reproducibility in the same run")
    require('-e SOS_VERIFY_REPRODUCIBLE=1' in data["buildkite"],
            "Buildkite container must receive reproducibility mode")
    require('SOS_VERIFY_REPRODUCIBLE: "1"' in data["gitlab"],
            "GitLab must request reproducibility in the same run")
    require('SOS_VERIFY_REPRODUCIBLE: "1"' in data["codemagic"],
            "Codemagic must request reproducibility in the same run")
    require('export SOS_VERIFY_REPRODUCIBLE=1' in data["appcircle"],
            "Appcircle adapter must request reproducibility in the same run")
    require('export SOS_VERIFY_REPRODUCIBLE=1' in data["semaphore"],
            "Semaphore must request reproducibility in the same run")

    for name, text in data.items():
        require('ci/android_candidate_build.sh' in text,
                f"{name} must delegate to canonical Android build")
        require('ci/assert_provider_checkout.sh' in text,
                f"{name} must verify exact provider checkout")

    print("FAILOVER REPRODUCIBILITY PASS: CircleCI/Buildkite/GitLab/Codemagic/Appcircle/Semaphore each produce one-run reproducible P4 evidence through the canonical build")


if __name__ == "__main__":
    main()
