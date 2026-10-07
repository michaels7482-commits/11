#!/bin/sh
set -eu
cd /workspace/v101-engine
export DANI_DATA_DIR=/workspace/v101-runtime
export DANI_MODELS=
export DANI_EMBEDDING_MODEL=
export DANI_CHROMIUM_EXECUTABLE=/usr/bin/chromium
if [ -d /workspace/v101-wheelhouse ]; then
  python3 scripts/assistant_setup.py --wheelhouse /workspace/v101-wheelhouse --data-dir "$DANI_DATA_DIR"
else
  python3 scripts/assistant_setup.py --data-dir "$DANI_DATA_DIR"
fi
.venv/bin/python -m pip check
.venv/bin/python -m danidin verify
