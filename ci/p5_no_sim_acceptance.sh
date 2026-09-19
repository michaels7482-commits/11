#!/usr/bin/env bash
set -euo pipefail
echo "P5_NO_SIM_LEGACY_RETIRED: this historical sub-oracle granted SEND_SMS on an emulator and is forbidden by the current P5 no-real-SMS contract." >&2
echo "P6 owns physical SIM/carrier SMS acceptance. Use ci/p5_emulator_from_p4.sh for P5." >&2
exit 2
