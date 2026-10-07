#!/usr/bin/env python3
"""Real server/worker/owner/desktop smoke test using disposable local data."""
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

import httpx

ROOT=Path(__file__).resolve().parents[1]


def main():
    report=dict(status="FAIL",stages=[],scope="Real loopback HTTP server and real local command; no model or browser mocks")
    with tempfile.TemporaryDirectory(prefix="dani-http-") as temporary:
        data=Path(temporary)
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1",0)); port=reservation.getsockname()[1]
        env={**os.environ,"DANI_DATA_DIR":temporary,"DANI_WORKSPACE_DIR":str(data/"workspace"),
             "DANI_PORT":str(port),"DANI_BIND":"127.0.0.1","DANI_MODELS":"","DANI_EMBEDDING_MODEL":"","DANI_MODEL_BACKEND":"ollama"}
        log=data/"server.log"
        with log.open("wb") as out:
            server=subprocess.Popen([sys.executable,"-m","danidin","serve"],cwd=ROOT,env=env,stdout=out,stderr=out)
            try:
                with httpx.Client(base_url=f"http://127.0.0.1:{port}",trust_env=False,timeout=10) as client:
                    deadline=time.monotonic()+15
                    while True:
                        try:
                            response=client.get("/api/status")
                            if response.status_code==401: break
                        except httpx.HTTPError: pass
                        if server.poll() is not None or time.monotonic()>deadline: raise RuntimeError("Local server did not start")
                        time.sleep(.1)
                    report["stages"].append("Real server starts and rejects unauthenticated requests")
                    def post(route,payload={}):
                        response=client.post(route,json=payload); response.raise_for_status(); return response.json()
                    auth=post("/api/session",{"token":(data/"access.token").read_text().strip()})
                    client.headers["X-CSRF-Token"]=auth["csrf"]
                    if not client.get("/api/status").json()["running"]: raise RuntimeError("Lifespan worker did not start")
                    report["stages"].append("Owner login, CSRF session, and real background worker")
                    (data/"fixtures"/"http.txt").write_text("Local open source research evidence",encoding="utf-8")
                    source=post("/api/sources",{"url":"fixture://http.txt","license":"user-authored"})
                    mission=post("/api/missions",{"title":"Local research","outcome":"Find local open source evidence","source_ids":[source["id"]]})
                    deadline=time.monotonic()+10
                    while True:
                        response=client.get("/api/missions/"+mission["id"]); response.raise_for_status(); detail=response.json()
                        if detail["mission"]["status"]=="DONE": break
                        if time.monotonic()>deadline: raise RuntimeError("Mission did not complete on live worker")
                        time.sleep(.1)
                    if len(detail["jobs"])!=3 or len(detail["findings"])!=1: raise RuntimeError("Unexpected scout/evidence result")
                    report["stages"].append("Live HTTP mission completes with three scouts and real evidence")
                    content="print('DANI_LOCAL_COMMAND_OK')\n"
                    preview=post("/api/workspace/write-preview",{"path":"smoke.py","content":content})
                    post("/api/approvals/"+preview["id"]+"/decide",{"approved":True})
                    receipt=post("/api/approvals/"+preview["id"]+"/execute")
                    if receipt["sha256"]!=hashlib.sha256(content.encode()).hexdigest(): raise RuntimeError("Write hash differs")
                    command=post("/api/workspace/command-preview",{"argv":["python","smoke.py"],"cwd":"."})
                    post("/api/approvals/"+command["id"]+"/decide",{"approved":True})
                    receipt=post("/api/approvals/"+command["id"]+"/execute")
                    if not receipt["ok"] or receipt["stdout"].strip()!="DANI_LOCAL_COMMAND_OK": raise RuntimeError("Actual command failed")
                    report["stages"].append("Exact owner-approved file write and Python command execute over live HTTP")
                    integrity=post("/api/integrity/verify")
                    if not integrity["events"]["ok"] or not integrity["evidence"]["ok"]: raise RuntimeError("Live ledger verification failed")
                    report["stages"].append("All resulting evidence and event hashes verify")
                    report["status"]="PASS"
            except Exception as exc: report["error"]=f"{type(exc).__name__}: {str(exc)[:300]}"
            finally:
                server.terminate()
                try: server.wait(timeout=15)
                except subprocess.TimeoutExpired: server.kill(); server.wait(timeout=5)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0 if report["status"]=="PASS" else 1


if __name__=="__main__": raise SystemExit(main())
