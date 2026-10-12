#!/usr/bin/env python3
"""Generate an optional user startup definition; never install or start it."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import getpass
import json
import os
from pathlib import Path
import plistlib
import subprocess
import sys
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
FORMATS = {"linux": "systemd", "darwin": "launchagent", "win32": "windows-task"}
ENV_KEYS = ("DANI_DATA_DIR", "DANI_WORKSPACE_DIR", "DANI_BIND", "DANI_PORT", "DANI_OLLAMA_HOST", "DANI_MODELS", "DANI_EMBEDDING_MODEL", "DANI_BROWSER_HEADED", "DANI_MODEL_BACKEND", "DANI_LOCAL_MODEL_URL", "DANI_LLAMA_CPP_URL")


def clean(value: str) -> str:
    if any(character in value for character in ("\x00", "\n", "\r")):
        raise ValueError("Service paths and values must not contain control characters")
    return value


def systemd_quote(value: str, *, executable: bool = False) -> str:
    value = clean(value).replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%")
    if executable:
        value = value.replace("$", "$$")
    return '"' + value + '"'


def environment(data_dir: Path, workspace: Path, port: int) -> dict[str, str]:
    values = {
        "DANI_DATA_DIR": str(data_dir), "DANI_WORKSPACE_DIR": str(workspace),
        "DANI_BIND": "127.0.0.1", "DANI_PORT": str(port),
        "DANI_OLLAMA_HOST": os.environ.get("DANI_OLLAMA_HOST", "http://127.0.0.1:11434"),
        "DANI_MODELS": os.environ.get("DANI_MODELS", "qwen2.5:3b,llama3.2:3b,gemma2:2b"),
        "DANI_EMBEDDING_MODEL": os.environ.get("DANI_EMBEDDING_MODEL", "nomic-embed-text"),
        "DANI_BROWSER_HEADED": os.environ.get("DANI_BROWSER_HEADED", "true"),
        "DANI_MODEL_BACKEND": os.environ.get("DANI_MODEL_BACKEND", "ollama"),
        "DANI_LOCAL_MODEL_URL": os.environ.get("DANI_LOCAL_MODEL_URL", "http://127.0.0.1:8080"),
        "DANI_LLAMA_CPP_URL": os.environ.get("DANI_LLAMA_CPP_URL", "http://127.0.0.1:8081"),
    }
    return {key: clean(value) for key, value in values.items()}


def systemd(python: Path, env: dict[str, str]) -> bytes:
    lines = ["[Unit]", "Description=Dani Din local owner-controlled runtime", "After=network.target", "", "[Service]", "Type=simple",
             "WorkingDirectory=" + systemd_quote(str(ROOT)),
             "ExecStart=" + systemd_quote(str(python), executable=True) + " -m danidin serve"]
    lines.extend("Environment=" + systemd_quote(key + "=" + value) for key, value in env.items())
    lines.extend(["Restart=on-failure", "RestartSec=5", "KillSignal=SIGINT", "TimeoutStopSec=90", "UMask=0077", "", "[Install]", "WantedBy=default.target", ""])
    return "\n".join(lines).encode("utf-8")


def launchagent(python: Path, env: dict[str, str], output: Path) -> bytes:
    return plistlib.dumps({
        "Label": "local.danidin", "ProgramArguments": [str(python), "-m", "danidin", "serve"],
        "WorkingDirectory": str(ROOT), "EnvironmentVariables": env,
        "RunAtLoad": True, "KeepAlive": {"SuccessfulExit": False}, "ThrottleInterval": 5,
        "ExitTimeOut": 90, "ProcessType": "Background",
        "StandardOutPath": str(output.parent / "danidin.stdout.log"),
        "StandardErrorPath": str(output.parent / "danidin.stderr.log"),
    }, fmt=plistlib.FMT_XML, sort_keys=False)


def windows_task(python: Path, config: Path, *, restart_check_minutes: int = 0) -> bytes:
    if restart_check_minutes not in (0, 15, 30):
        raise ValueError("Unsupported Windows restart-check interval")
    namespace = "http://schemas.microsoft.com/windows/2004/02/mit/task"
    ET.register_namespace("", namespace)
    def node(parent, name, text=None, **attrs):
        element = ET.SubElement(parent, "{" + namespace + "}" + name, attrs)
        if text is not None:
            element.text = text
        return element
    task = ET.Element("{" + namespace + "}Task", {"version": "1.4"})
    user = getpass.getuser()
    domain = os.environ.get("USERDOMAIN", "")
    owner = clean(domain + "\\" + user if domain else user)
    registration = node(task, "RegistrationInfo")
    node(registration, "Description", "Dani Din local runtime, generated for this user's login session")
    triggers = node(task, "Triggers")
    trigger = node(triggers, "LogonTrigger")
    node(trigger, "Enabled", "true")
    node(trigger, "UserId", owner)
    if restart_check_minutes:
        # Another trigger on this same task, never a second service/task.
        # It does not wake a sleeping computer or run before user logon.
        check = node(triggers, "CalendarTrigger")
        node(check, "Enabled", "true")
        current = datetime.now().astimezone()
        # A midnight boundary may be stale when task XML is generated late.
        # Use the next whole interval so the first planned check is not in the past.
        remaining = restart_check_minutes - (current.minute % restart_check_minutes)
        first_due = current.replace(second=0, microsecond=0) + timedelta(minutes=remaining)
        node(check, "StartBoundary", first_due.strftime("%Y-%m-%dT%H:%M:%S"))
        repeat = node(check, "Repetition")
        node(repeat, "Interval", f"PT{restart_check_minutes}M")
        node(repeat, "Duration", "P1D")
        node(repeat, "StopAtDurationEnd", "false")
        daily = node(check, "ScheduleByDay")
        node(daily, "DaysInterval", "1")
    principals = node(task, "Principals")
    principal = node(principals, "Principal", id="Owner")
    node(principal, "UserId", owner)
    node(principal, "LogonType", "InteractiveToken")
    node(principal, "RunLevel", "LeastPrivilege")
    settings = node(task, "Settings")
    for key, value in {"MultipleInstancesPolicy": "IgnoreNew", "DisallowStartIfOnBatteries": "false", "StopIfGoingOnBatteries": "false",
                       "AllowHardTerminate": "true", "StartWhenAvailable": "true", "RunOnlyIfNetworkAvailable": "false",
                       "AllowStartOnDemand": "true", "Enabled": "true", "ExecutionTimeLimit": "PT0S"}.items():
        node(settings, key, value)
    restart = node(settings, "RestartOnFailure")
    node(restart, "Interval", "PT1M")
    node(restart, "Count", "3")
    action = node(node(task, "Actions", Context="Owner"), "Exec")
    node(action, "Command", str(python))
    node(action, "Arguments", subprocess.list2cmdline([str(ROOT / "scripts" / "service_runner.py"), "--config", str(config)]))
    node(action, "WorkingDirectory", str(ROOT))
    ET.indent(task)
    return ET.tostring(task, encoding="utf-8", xml_declaration=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=tuple(FORMATS.values()), default=FORMATS.get(sys.platform))
    parser.add_argument("--output", required=True, type=Path, help="Explicit file inside this project, e.g. config/services/danidin.service")
    parser.add_argument("--data-dir", type=Path, default=Path(os.environ.get("DANI_DATA_DIR", ROOT / "data")))
    parser.add_argument("--workspace-dir", type=Path)
    parser.add_argument("--port", type=int, default=int(os.environ.get("DANI_PORT", "7475")))
    parser.add_argument("--restart-check-minutes", type=int, choices=(0, 15, 30), default=0,
                        help="Optional Windows task recovery check; off by default and never wakes the PC")
    args = parser.parse_args()
    if not args.format:
        parser.error("Choose --format for this operating system")
    if not 1024 <= args.port <= 65535:
        parser.error("Port must be between 1024 and 65535")
    if args.restart_check_minutes and args.format != "windows-task":
        parser.error("Restart-check is supported only by the optional Windows task")
    output = args.output.expanduser().resolve()
    if not output.is_relative_to(ROOT) or output == ROOT:
        parser.error("Output must be a file inside the project; service installation is a separate user action")
    if output.exists():
        parser.error("Output already exists; choose another name or remove it yourself after review")
    data = args.data_dir.expanduser().resolve()
    workspace = args.workspace_dir or Path(os.environ.get("DANI_WORKSPACE_DIR", data / "workspace"))
    env = environment(data, workspace.expanduser().resolve(), args.port)
    python = ROOT / (".venv/Scripts/python.exe" if args.format == "windows-task" else ".venv/bin/python")
    sidecar = output.with_suffix(output.suffix + ".env.json")
    if args.format == "windows-task" and sidecar.exists():
        parser.error("The Windows environment sidecar already exists; choose another output name")
    payload = systemd(python, env) if args.format == "systemd" else launchagent(python, env, output) if args.format == "launchagent" else windows_task(python, sidecar, restart_check_minutes=args.restart_check_minutes)
    output.parent.mkdir(parents=True, exist_ok=True)
    if args.format == "windows-task":
        with sidecar.open("x", encoding="utf-8") as stream:
            json.dump({"version": 1, "project_root": str(ROOT), "environment": env}, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    with output.open("xb") as stream:
        stream.write(payload)
    if os.name != "nt":
        output.chmod(0o600)
        if sidecar.exists():
            sidecar.chmod(0o600)
    print(json.dumps({"generated_at": datetime.now(timezone.utc).isoformat(), "format": args.format, "output": str(output),
                      "python": str(python), "interpreter_exists": python.is_file(),
                      "environment_file": str(sidecar) if args.format == "windows-task" else None,
                      "installed": False, "started": False, "restart_check_minutes": args.restart_check_minutes,
                      "scope": "Definition for this machine's absolute project paths; review and install it yourself, after installing the project."}, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as exc:
        print(f"Service definition was not installed: {exc}", file=sys.stderr)
        raise SystemExit(1)
