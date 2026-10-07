from __future__ import annotations

import argparse
import asyncio
import json
import os
import sqlite3
import sys
from pathlib import Path

from .config import Settings
from .storage import Store


def dump(value): print(json.dumps(value,ensure_ascii=False,indent=2,default=str))


def build_engine(settings):
    from .engine import Engine
    return Engine(Store(settings),settings)


def main():
    parser=argparse.ArgumentParser(description="Dani Din — standalone local agent and desktop workspace, no credits")
    parser.add_argument("--data-dir",type=Path)
    sub=parser.add_subparsers(dest="command",required=True)
    for command in ("init","company-init","serve","demo","doctor","verify","snapshot","token","stop","mcp","chat","lab"):
        sub.add_parser(command)
    restore=sub.add_parser("restore"); restore.add_argument("name")
    args=parser.parse_args()
    settings=Settings.from_env()
    if args.data_dir: settings.data_dir=args.data_dir.expanduser().resolve()
    settings.ensure()
    if args.command=="token":
        print(settings.token_path.read_text().strip()); return 0
    if args.command=="init":
        Store(settings)
        dump(dict(ok=True,data_dir=str(settings.data_dir),workspace=str(settings.workspace_dir),
                  dashboard=f"http://127.0.0.1:{settings.port}",token_file=str(settings.token_path),
                  next="python -m danidin serve")); return 0
    if args.command=="company-init":
        engine=build_engine(settings)
        engine.marathon.install_loops()
        dump(engine.marathon.status()); return 0
    if args.command=="serve":
        import uvicorn
        from .api import create_app
        uvicorn.run(create_app(settings=settings),host=settings.host,port=settings.port,access_log=False,
                    log_level="info",server_header=False,proxy_headers=False); return 0
    if args.command=="mcp":
        from .mcp import serve_stdio
        asyncio.run(serve_stdio(build_engine(settings))); return 0
    if args.command=="doctor":
        engine=build_engine(settings)
        from importlib.metadata import version
        import shutil
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p: browser_installed=Path(p.chromium.executable_path).is_file()
        health=asyncio.run(engine.router.health())
        dump(dict(python=sys.version.split()[0],runtime=engine.status(),
                  disk_free_bytes=shutil.disk_usage(settings.data_dir).free,
                  packages={p:version(p) for p in ("fastapi","httpx","playwright","uvicorn")},
                  browser_executable_present=browser_installed,browser_launched=False,models=health))
        return 0
    if args.command=="stop":
        import httpx
        # Explicit local credential, never use environment proxy settings.
        with httpx.Client(base_url=f"http://127.0.0.1:{settings.port}",trust_env=False,timeout=70) as client:
            r=client.post("/api/session",json={"token":settings.token_path.read_text().strip()})
            r.raise_for_status()
            payload=r.json()
            csrf=payload.get("csrf") or payload.get("csrf_token")
            r=client.post("/api/worker/stop",headers={"X-CSRF-Token":csrf},json={})
            r.raise_for_status(); dump(r.json())
        return 0
    try: engine=build_engine(settings)
    except sqlite3.DatabaseError:
        if args.command!="restore": raise
        from .recovery import restore_corrupt_database
        dump(restore_corrupt_database(settings,args.name)); return 0
    if args.command=="verify":
        with engine.store.connect() as c:
            integrity=c.execute("PRAGMA integrity_check").fetchone()[0]
            foreign_keys=[tuple(r) for r in c.execute("PRAGMA foreign_key_check")]
        result=dict(database=integrity,foreign_key_errors=foreign_keys,
                    events=engine.store.verify_events(),evidence=engine.store.verify_evidence())
        result["ok"]=integrity=="ok" and not foreign_keys and result["events"]["ok"] and result["evidence"]["ok"]
        dump(result); return 0 if result["ok"] else 1
    if args.command=="chat":
        async def converse():
            print("דני־דין מקומי. exit לסיום. הצעות כתיבה ופקודות מחייבות אישור בלוח הבקרה.")
            while True:
                try: line=await asyncio.to_thread(input,"אתה> ")
                except EOFError: break
                if line.strip().lower() in {"exit","quit"}: break
                if line.strip(): dump(await engine.ask(line))
        asyncio.run(converse()); return 0
    worker_lock=engine._runtime_lock
    worker_lock.acquire()
    try:
        if args.command=="snapshot": dump(engine.snapshots.create()); return 0
        if args.command=="restore": dump(engine.snapshots.restore(args.name)); return 0
        if args.command=="lab":
            report=engine.training.run(); dump(report); return 0 if report.get("status")=="PASSED" else 1
        if args.command=="demo":
            fixture=settings.fixtures_dir/"local-demo.txt"
            fixture.write_text("Dani Din local open source release\nA free local system: agents, evidence, memory, recovery and human control.\nמערכת מקומית עם זיכרון, משימות ושליטה אנושית.\n",encoding="utf-8")
            source=engine.create_source("fixture://local-demo.txt",license="user-authored")
            mission=engine.create_mission("Local open source release","Find free local agents and evidence",[source["id"]])
            for _ in range(20):
                if not engine.run_once(): break
            state=engine.store.one("SELECT * FROM missions WHERE id=?",(mission["id"],))
            dump(dict(mission=state,jobs=engine.store.all("SELECT * FROM jobs WHERE mission_id=?",(mission["id"],)),
                      findings=engine.store.all("SELECT f.* FROM findings f JOIN mission_findings mf ON mf.finding_id=f.id WHERE mf.mission_id=?",(mission["id"],)),
                      verification=dict(events=engine.store.verify_events(),evidence=engine.store.verify_evidence())))
            return 0 if state["status"]=="DONE" else 1
    finally: worker_lock.release()
    return 0


if __name__=="__main__":
    try: raise SystemExit(main())
    except (ValueError,RuntimeError,OSError) as exc:
        print(f"{type(exc).__name__}: {exc}",file=sys.stderr); raise SystemExit(1)
