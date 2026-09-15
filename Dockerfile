# syntax=docker/dockerfile:1.7
FROM ghcr.io/redmadrobot/android/android-sdk:36-ndk-26.2.11394342-20260805@sha256:5ba2f1b929d3792784c451ccf05ad48bcd2662d05110ef557d693148e570c6f7 AS build

WORKDIR /workspace
COPY . .

SHELL ["/bin/bash", "-o", "pipefail", "-c"]
RUN set -euo pipefail; \
    test "$(uname -s)" = Linux; \
    case "$(uname -m)" in x86_64|amd64) ;; *) echo "RAILWAY_P4_FAIL: unsupported builder architecture $(uname -m)" >&2; exit 30 ;; esac; \
    rm -f Dockerfile railpack.json; \
    rm -rf .git; \
    git init -q; \
    git add -f -A; \
    TREE="$(git write-tree)"; \
    test "$TREE" = 7ef7ed2ec73c3caf98089e33b71b4ff983acfb5e || { echo "RAILWAY_P4_FAIL: reconstructed source tree $TREE does not match canonical RC tree" >&2; exit 91; }; \
    COMMIT="$(printf 'tree 7ef7ed2ec73c3caf98089e33b71b4ff983acfb5e\nparent dce3b2ad53b6d1a9ad9fde5e403a34aa7bf29396\nauthor michaels7482-commits <michael.s7482@gmail.com> 1789310428 +0300\ncommitter michaels7482-commits <michael.s7482@gmail.com> 1789310428 +0300\n\nsafety: make WhatsApp fallback truth explicit' | git hash-object -t commit -w --stdin)"; \
    test "$COMMIT" = 2f7488a33ceea6a96c7137765b267ee82b5de3b7 || { echo "RAILWAY_P4_FAIL: reconstructed commit $COMMIT does not match canonical RC SHA" >&2; exit 92; }; \
    git update-ref refs/heads/build/sos-rc-2026-09-13-2f7488a33ceea6a96c7137765b267ee82b5de3b7 "$COMMIT"; \
    git symbolic-ref HEAD refs/heads/build/sos-rc-2026-09-13-2f7488a33ceea6a96c7137765b267ee82b5de3b7; \
    git reset -q --hard "$COMMIT"; \
    test "$(git rev-parse HEAD)" = 2f7488a33ceea6a96c7137765b267ee82b5de3b7; \
    test "$(git rev-parse 'HEAD^{tree}')" = 7ef7ed2ec73c3caf98089e33b71b4ff983acfb5e; \
    test -z "$(git status --porcelain=v1 --untracked-files=all)"; \
    export GRADLE_OPTS='-Dorg.gradle.jvmargs=-Xmx512m -Dorg.gradle.daemon=false -Dorg.gradle.workers.max=1'; \
    export SOS_VERIFY_REPRODUCIBLE=1; \
    export SOS_REQUIRE_FROZEN_RC=1; \
    export SOS_EXPECTED_SOURCE_REF=build/sos-rc-2026-09-13-2f7488a33ceea6a96c7137765b267ee82b5de3b7; \
    export SOS_EXPECTED_SOURCE_SHA=2f7488a33ceea6a96c7137765b267ee82b5de3b7; \
    export SOS_DIST_DIR=/workspace/dist/railway-p4; \
    bash ci/android_candidate_build.sh; \
    test -s /workspace/dist/railway-p4/status.txt; \
    grep -Fxq 'result=PASS' /workspace/dist/railway-p4/status.txt

FROM python:3.13-slim
WORKDIR /evidence
COPY --from=build /workspace/dist/railway-p4/ /evidence/
ENV PORT=8080
CMD ["sh", "-c", "exec python3 -m http.server ${PORT:-8080} --directory /evidence"]
