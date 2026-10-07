#!/usr/bin/env python3
"""MCP launcher usable from any working directory, including GUI clients."""
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ.setdefault("DANI_DATA_DIR",str(ROOT/"data"))

from danidin.__main__ import main

if __name__=="__main__":
    sys.argv=[sys.argv[0],"mcp"]
    raise SystemExit(main())
