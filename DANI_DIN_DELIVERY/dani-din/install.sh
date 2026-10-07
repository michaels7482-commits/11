#!/usr/bin/env sh
set -eu
PROJECT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$PROJECT_DIR"
if command -v python3 >/dev/null 2>&1; then
    exec python3 scripts/bootstrap.py "$@"
fi
printf '%s\n' 'Python 3.12+ is required. Install Python and rerun this command.' >&2
exit 1

