#!/usr/bin/env python3
"""Load a generated local service environment and start the loopback application."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
ENV_KEYS = {"DANI_DATA_DIR", "DANI_WORKSPACE_DIR", "DANI_BIND", "DANI_PORT", "DANI_OLLAMA_HOST", "DANI_MODELS", "DANI_EMBEDDING_MODEL", "DANI_BROWSER_HEADED", "DANI_MODEL_BACKEND", "DANI_LOCAL_MODEL_URL", "DANI_LLAMA_CPP_URL"}
REQUIRED_KEYS = ENV_KEYS - {"DANI_MODEL_BACKEND", "DANI_LOCAL_MODEL_URL", "DANI_LLAMA_CPP_URL"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    config = args.config.resolve()
    if not config.is_relative_to(ROOT) or config.stat().st_size > 65536:
        parser.error("Service configuration must be a small file inside this project")
    values = json.loads(config.read_text(encoding="utf-8"))
    environment = values.get("environment")
    if (values.get("version") != 1 or values.get("project_root") != str(ROOT) or not isinstance(environment, dict)
            or not REQUIRED_KEYS.issubset(environment) or not set(environment).issubset(ENV_KEYS)
            or environment.get("DANI_BIND") != "127.0.0.1"):
        parser.error("Invalid local service environment")
    for name, value in environment.items():
        if not isinstance(value, str) or any(character in value for character in ("\x00", "\n", "\r")):
            parser.error("Invalid environment value")
        os.environ[name] = value
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    sys.argv = [sys.argv[0], "serve"]
    from danidin.__main__ import main as app_main
    return app_main()


if __name__ == "__main__":
    raise SystemExit(main())
