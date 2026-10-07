#!/usr/bin/env python3
"""Explicit, non-destructive installation into this checkout's local venv."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
import venv


ROOT = Path(__file__).resolve().parents[1]


def run(argv: list[str]) -> None:
    print("Running:", " ".join(str(part) for part in argv), flush=True)
    subprocess.run(argv, cwd=ROOT, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    access = parser.add_mutually_exclusive_group()
    access.add_argument("--allow-network", action="store_true", help="Explicitly allow pip to download Python packages")
    access.add_argument("--wheelhouse", type=Path, help="Install entirely offline from a local directory of wheels")
    parser.add_argument("--download-wheelhouse", type=Path, help="With --allow-network, prepare wheels for a later offline installation, then exit")
    parser.add_argument("--skip-init", action="store_true", help="Install dependencies without initializing app data")
    args = parser.parse_args()
    if sys.version_info < (3, 12):
        parser.error("Python 3.12 or newer is required. Install it before running this script.")
    if not args.allow_network and args.wheelhouse is None:
        parser.error("Choose --allow-network or --wheelhouse PATH. This installer never enables downloads implicitly.")
    if args.download_wheelhouse is not None and not args.allow_network:
        parser.error("--download-wheelhouse requires --allow-network")
    lock = ROOT / "requirements.lock"
    if not lock.is_file() or not lock.read_text(encoding="utf-8").strip():
        parser.error("requirements.lock is missing or empty; use the complete verified release archive.")
    wheelhouse = args.wheelhouse.expanduser().resolve() if args.wheelhouse is not None else None
    if wheelhouse is not None and not wheelhouse.is_dir():
        parser.error(f"Wheelhouse does not exist: {wheelhouse}")
    environment = ROOT / ".venv"
    if environment.is_symlink():
        parser.error("Refusing to modify a symbolic-link .venv. Use a normal project directory.")
    python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if environment.exists() and not python.is_file():
        parser.error(".venv exists but has no usable interpreter; rename it yourself before retrying.")
    if not environment.exists():
        print(f"Creating isolated Python environment: {environment}", flush=True)
        venv.EnvBuilder(with_pip=True).create(environment)
    run([str(python), "-c", "import sys; assert sys.version_info >= (3, 12), 'Existing venv requires Python 3.12+'"])
    pip = [str(python), "-m", "pip", "--disable-pip-version-check"]
    if args.download_wheelhouse is not None:
        destination = args.download_wheelhouse.expanduser().resolve()
        destination.mkdir(parents=True, exist_ok=True)
        run(pip + ["download", "--only-binary=:all:", "--no-deps", "--dest", str(destination), "-r", str(lock)])
        print(f"Wheelhouse prepared at {destination}; it targets this machine's OS, architecture and Python version.")
        return 0
    command = pip + ["install", "--require-virtualenv", "--no-deps", "-r", str(lock)]
    if wheelhouse is not None:
        command += ["--no-index", "--find-links", str(wheelhouse)]
    run(command)
    run(pip + ["check"])
    if not args.skip_init:
        run([str(python), "-m", "danidin", "init"])
    print("Installation complete. Run start.sh (Linux/macOS) or start.cmd (Windows).")
    print("No local model or browser binary has been downloaded by this installer.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as exc:
        print(f"Installation stopped: command returned {exc.returncode}. Existing app data was not removed.", file=sys.stderr)
        raise SystemExit(exc.returncode or 1)

