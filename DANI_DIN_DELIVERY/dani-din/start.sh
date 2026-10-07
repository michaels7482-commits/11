#!/usr/bin/env sh
set -eu
PROJECT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$PROJECT_DIR"
if [ ! -x .venv/bin/python ]; then
    printf '%s\n' 'Run: sh install.sh --allow-network' 'Or: sh install.sh --wheelhouse /path/to/wheels' >&2
    exit 1
fi
exec .venv/bin/python scripts/desktop_launcher.py "$@"
