#!/usr/bin/env bash
set -euo pipefail

# Controller-only adapter for any authenticated Linux x86_64 Docker host.
# It intentionally contains no product-build logic. The already-reviewed
# Docker/exact-RC implementation remains ci/buildkite_exact_rc_bootstrap.sh.
# This adapter only proves the host is an admissible execution surface and then
# delegates. Product Source of Truth remains the frozen full-SHA RC.

fail() {
  echo "DOCKER_HOST_EXACT_RC_FAIL: $*" >&2
  exit 2
}

ROOT="$(git rev-parse --show-toplevel 2>/dev/null)" || fail "not inside the controller Git checkout"
cd "$ROOT"

HOST_OS="$(uname -s)"
HOST_ARCH="$(uname -m)"
case "$HOST_OS:$HOST_ARCH" in
  Linux:x86_64|Linux:amd64) ;;
  *) fail "unsupported host architecture $HOST_OS:$HOST_ARCH; require genuine Linux x86_64/amd64" ;;
esac

for cmd in git bash python3 docker sed awk grep; do
  command -v "$cmd" >/dev/null 2>&1 || fail "required host command missing: $cmd"
done

docker info >/dev/null 2>&1 || fail "Docker daemon is unavailable"

EXPECTED_CONTROLLER_BRANCH="candidate/sos-integrated-2026-09-12"
CURRENT_BRANCH="$(git symbolic-ref --quiet --short HEAD 2>/dev/null || true)"
[ "$CURRENT_BRANCH" = "$EXPECTED_CONTROLLER_BRANCH" ] || fail "controller checkout must be $EXPECTED_CONTROLLER_BRANCH, got ${CURRENT_BRANCH:-DETACHED}"
[ -z "$(git status --porcelain=v1 --untracked-files=all)" ] || fail "controller worktree is dirty"

[ -s ci/buildkite_exact_rc_bootstrap.sh ] || fail "canonical Docker-host delegate is missing"

# Delegate only. The target script independently resolves dual SoT, verifies
# remote RC SHA/root tree, creates a self-contained exact-RC clone, runs the
# immutable Android-ready image, requires reproducibility and validates P4
# evidence. Its receipt deliberately claims no promotion until independent
# artifact retrieval verification occurs.
bash ci/buildkite_exact_rc_bootstrap.sh

echo "DOCKER_HOST_EXACT_RC_ADAPTER_PASS=1"
