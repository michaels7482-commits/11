#!/usr/bin/env python3
"""Actual Chromium UI verification on a disposable, loopback-only app instance."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time

import httpx

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def wait_until(predicate,timeout=15):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        if predicate():return
        time.sleep(.05)
    raise RuntimeError('Bounded UI condition did not complete')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-test-no-sandbox',action='store_true',help='Explicitly allow root-container UI-only Chromium; production Netz keeps its sandbox')
    args=parser.parse_args()
    from playwright.sync_api import sync_playwright
    from danidin.config import Settings
    from danidin.ui_bootstrap import issue
    destination=ROOT/'artifacts/ui';destination.mkdir(parents=True,exist_ok=True)
    report={'status':'FAIL','scope':'Real isolated Chromium, real loopback API and JavaScript; no live models or external sources','sandbox_disabled_for_ui_test':args.allow_test_no_sandbox,'checks':[]}
    with tempfile.TemporaryDirectory(prefix='dani-ui-') as folder:
        with socket.socket() as reservation:reservation.bind(('127.0.0.1',0));port=reservation.getsockname()[1]
        settings=Settings(Path(folder),port=port,models=(),embedding_model='')
        env={**os.environ,'DANI_DATA_DIR':folder,'DANI_WORKSPACE_DIR':str(settings.workspace_dir),'DANI_PORT':str(port),'DANI_MODELS':'','DANI_EMBEDDING_MODEL':''}
        with (Path(folder)/'server.log').open('wb') as out:
            process=subprocess.Popen([sys.executable,'-m','danidin','serve'],cwd=ROOT,env=env,stdout=out,stderr=out)
            try:
                address=f'http://127.0.0.1:{port}'
                with httpx.Client(base_url=address,trust_env=False) as client:
                    deadline=time.monotonic()+20
                    while True:
                        try:
                            if client.get('/api/ready').status_code==200:break
                        except httpx.HTTPError:pass
                        if process.poll() is not None or time.monotonic()>deadline:raise RuntimeError('UI server did not start')
                        time.sleep(.1)
                nonce=issue(settings)
                with sync_playwright() as p:
                    executable=shutil.which('chromium') or p.chromium.executable_path
                    browser=p.chromium.launch(executable_path=executable,headless=True,chromium_sandbox=not args.allow_test_no_sandbox,timeout=15000)
                    try:
                        context=browser.new_context(viewport={'width':1440,'height':1100},locale='he-IL')
                        page=context.new_page();page.set_default_timeout(15000);errors=[]
                        page.on('pageerror',lambda error:errors.append(str(error)))
                        page.goto(address+'/#start='+nonce,wait_until='networkidle')
                        page.wait_for_selector('#workspace:not(.hidden)')
                        wait_until(lambda:page.locator('#v101-metrics > *').count()>=3)
                        assert page.evaluate('location.hash')=='','Launcher handoff remained in URL'
                        assert page.locator('html').get_attribute('dir')=='rtl','RTL missing'
                        assert page.locator('.sidebar nav button').count()==16,'Primary rooms missing'
                        report['checks'].append('One-use launcher login, removed nonce, RTL and 16 navigation rooms')
                        page.screenshot(path=str(destination/'home-desktop.png'),full_page=True)
                        for room in ['company','continuity','detectives','settings','security','audit','studio','ramzor','playroom','photography','memory','missions','research-lab','council','browser']:
                            page.locator(f'.sidebar nav button[data-tab="{room}"]').click()
                            page.wait_for_selector('#'+room+':not(.hidden)')
                        assert not errors,errors
                        report['checks'].append('All primary rooms navigate without JavaScript runtime errors')
                        page.locator('.sidebar nav button[data-tab="company"]').click()
                        wait_until(lambda: page.locator('#company-departments .list-item').count()==12)
                        assert page.locator('#company-department-select option').count()==12,'Department choices missing'
                        page.locator('#company-install-loops').click()
                        wait_until(lambda: page.locator('#company-loops .list-item').count()==5)
                        page.locator('#company-intake-form textarea').fill('אני לא מרוצה, צריך לרכז את המשימות')
                        page.locator('#company-intake-form button').click()
                        wait_until(lambda: page.locator('#company-intake .list-item').count()>=1)
                        assert 'הילה' not in page.locator('body').inner_text(),'Old executive identity exposed'
                        report['checks'].append('Twelve departments, five durable loops, local speech task intake and single public manager')
                        page.locator('.sidebar nav button[data-tab="overview"]').click()
                        page.locator('#home-question').fill('שלום, האם המודל המקומי זמין?')
                        page.locator('#home-chat-form button[type="submit"]').click()
                        wait_until(lambda:page.locator('#home-chat-form button[type="submit"]').is_enabled())
                        assert not errors,errors
                        report['checks'].append('Streaming chat handles unavailable models through the real API')
                        page.set_viewport_size({'width':390,'height':844})
                        assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth+1'),'Mobile layout overflows horizontally'
                        page.screenshot(path=str(destination/'home-mobile.png'),full_page=True)
                        report['checks'].append('Mobile viewport has no horizontal overflow')
                    finally:browser.close()
                report['status']='PASS'
            finally:
                process.terminate()
                try:process.wait(timeout=15)
                except subprocess.TimeoutExpired:process.kill();process.wait()
    report['artifacts']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in destination.glob('*.png')}
    (destination/'ui_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0


if __name__=='__main__':raise SystemExit(main())
