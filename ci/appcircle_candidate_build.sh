#!/usr/bin/env bash
set -euo pipefail

# Appcircle adapter only. The canonical build implementation remains
# ci/android_candidate_build.sh and must not be duplicated here.
if [ "${AC_APPCIRCLE:-}" != "true" ]; then
  echo "APPCIRCLE_FAIL: AC_APPCIRCLE=true is required" >&2
  exit 81
fi

: "${AC_GIT_COMMIT:?APPCIRCLE_FAIL: AC_GIT_COMMIT is required}"
: "${AC_GIT_BRANCH:?APPCIRCLE_FAIL: AC_GIT_BRANCH is required}"

case "$AC_GIT_BRANCH" in
  build/sos-rc-*) ;;
  *)
    echo "APPCIRCLE_FAIL: P4 builder accepts frozen RC branches only; got '$AC_GIT_BRANCH'" >&2
    exit 82
    ;;
esac

export SOS_VERIFY_REPRODUCIBLE=1
export SOS_REQUIRE_FROZEN_RC=1
bash ci/assert_provider_checkout.sh
exec bash ci/android_candidate_build.sh
