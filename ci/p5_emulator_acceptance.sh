#!/usr/bin/env bash
set -euo pipefail
echo "P5_LEGACY_ACCEPTANCE_RETIRED: historical hard-coded-SHA/automated-core path cannot produce current P5 evidence." >&2
echo "Use ci/p5_emulator_from_p4.sh with the independently promoted P4 evidence directory." >&2
exit 2
