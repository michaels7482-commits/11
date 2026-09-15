#!/usr/bin/env bash
set -euo pipefail

RC_SHA="2f7488a33ceea6a96c7137765b267ee82b5de3b7"
RC_TREE="7ef7ed2ec73c3caf98089e33b71b4ff983acfb5e"
RC_PARENT="dce3b2ad53b6d1a9ad9fde5e403a34aa7bf29396"
RC_REF="build/sos-rc-2026-09-13-${RC_SHA}"

[ "$(uname -s)" = "Linux" ] || { echo "RAILWAY_P4_FAIL: Linux required" >&2; exit 30; }
case "$(uname -m)" in
  x86_64|amd64) ;;
  *) echo "RAILWAY_P4_FAIL: unsupported builder architecture $(uname -m)" >&2; exit 30 ;;
esac

# Executor-only files must never enter the canonical product tree.
rm -f railpack.json railway_p4_entry.sh
rm -rf .git

git init -q
git add -f -A
TREE="$(git write-tree)"
[ "$TREE" = "$RC_TREE" ] || {
  echo "RAILWAY_P4_FAIL: reconstructed source tree $TREE != canonical $RC_TREE" >&2
  exit 91
}

COMMIT="$(printf 'tree %s\nparent %s\nauthor michaels7482-commits <michael.s7482@gmail.com> 1789310428 +0300\ncommitter michaels7482-commits <michael.s7482@gmail.com> 1789310428 +0300\n\nsafety: make WhatsApp fallback truth explicit' "$RC_TREE" "$RC_PARENT" | git hash-object -t commit -w --stdin)"
[ "$COMMIT" = "$RC_SHA" ] || {
  echo "RAILWAY_P4_FAIL: reconstructed commit $COMMIT != canonical $RC_SHA" >&2
  exit 92
}

git update-ref "refs/heads/$RC_REF" "$COMMIT"
git symbolic-ref HEAD "refs/heads/$RC_REF"
git reset -q --hard "$COMMIT"
[ "$(git rev-parse HEAD)" = "$RC_SHA" ]
[ "$(git rev-parse 'HEAD^{tree}')" = "$RC_TREE" ]
[ -z "$(git status --porcelain=v1 --untracked-files=all)" ] || {
  echo "RAILWAY_P4_FAIL: reconstructed RC worktree is not clean" >&2
  git status --porcelain=v1 --untracked-files=all >&2
  exit 93
}

export GRADLE_OPTS="-Dorg.gradle.jvmargs=-Xmx512m -Dorg.gradle.daemon=false -Dorg.gradle.workers.max=1"
export SOS_VERIFY_REPRODUCIBLE=1
export SOS_REQUIRE_FROZEN_RC=1
export SOS_EXPECTED_SOURCE_REF="$RC_REF"
export SOS_EXPECTED_SOURCE_SHA="$RC_SHA"
export SOS_DIST_DIR="$PWD/dist/railway-p4"

bash ci/android_candidate_build.sh
