"""Integration contracts for the canonical manager and five durable loops."""
import json
from pathlib import Path
import tempfile
import unittest

import httpx

from danidin.config import Settings
from danidin.engine import Engine
from danidin.storage import Store
from danidin.policy import PolicyError


class MarathonRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = Settings(Path(self.temp.name), models=(), embedding_model='')
        self.engine = Engine(Store(self.settings), self.settings)

    def test_canonical_manager_preserves_legacy_state_without_second_identity(self):
        self.assertTrue(hasattr(self.engine, 'manager'), 'Canonical Dani-Din manager is missing')
        self.assertIs(self.engine.hila, self.engine.manager)
        self.assertEqual(type(self.engine.manager).__name__, 'DaniDinManager')
        project = self.engine.manager.create_project('ניהול החברה')
        again = Engine(Store(self.settings), self.settings)
        self.assertEqual(again.manager.state(project['id'])['title'], 'ניהול החברה')

    def test_five_loops_install_once_and_survive_restart(self):
        self.assertTrue(hasattr(self.engine, 'marathon'), 'Marathon runtime is missing')
        first = self.engine.marathon.install_loops()
        second = self.engine.marathon.install_loops()
        self.assertEqual(len(first), 5)
        self.assertEqual({x['id'] for x in first}, {x['id'] for x in second})
        again = Engine(Store(self.settings), self.settings)
        self.assertEqual(len(again.marathon.loop_status()), 5)
        self.assertEqual({x['config']['cron'] for x in first},
                         {'0 * * * *', '15 * * * *', '30 * * * *', '45 * * * *', '55 * * * *'})

    def test_real_loop_has_intact_evidence_and_idempotent_receipt(self):
        self.assertTrue(hasattr(self.engine, 'marathon'), 'Marathon runtime is missing')
        loops = self.engine.marathon.install_loops()
        schedule = next(x for x in loops if x['metadata']['marathon_loop'] == 'quality')
        dispatch = {'id': 'local-qc-1', 'idempotency_key': 'local-qc-1'}
        first = self.engine._dispatch_schedule(schedule, dispatch)
        second = self.engine._dispatch_schedule(schedule, dispatch)
        self.assertEqual(first, second)
        self.assertTrue(all(x['passed'] for x in self.engine.truth.evidence_checks([first['evidence_id']])))
        self.assertEqual(self.engine.store.one('SELECT count(*) n FROM receipts')['n'], 1)
        self.assertFalse(self.engine.marathon.status()['global_done_allowed'])

    def test_restart_completes_existing_queued_work(self):
        self.assertTrue(hasattr(self.engine, 'marathon'), 'Marathon runtime is missing')
        fixture = self.settings.fixtures_dir / 'restart.txt'
        fixture.write_text('Local workflow evidence and recovery.', encoding='utf-8')
        source = self.engine.create_source('fixture://restart.txt', license='user-authored')
        mission = self.engine.create_mission('בדיקת חידוש', 'בדוק מקור מקומי', [source['id']])
        self.engine.marathon.install_loops()
        again = Engine(Store(self.settings), self.settings)
        for _ in range(10):
            if not again.run_once():
                break
        self.assertEqual(again.store.one('SELECT status FROM missions WHERE id=?', (mission['id'],))['status'], 'DONE')
        self.assertTrue(again.store.verify_events()['ok'])

    def test_local_pass_cannot_turn_missing_target_gates_into_global_done(self):
        from danidin.stability_os import CoverageSurface, SurfaceState
        evidence = self.engine.store.put_evidence(b'local observation', 'TEST', 'scope')
        self.engine.marathon.stability.register(CoverageSurface('local-core', SurfaceState.PASS, (evidence['id'],)))
        self.assertFalse(self.engine.marathon.status()['global_done_allowed'])

    def test_tombstoned_source_blocks_new_work(self):
        from danidin.supersession import AuthorityItem, AuthorityState
        source = self.engine.create_source('fixture://retired.txt')
        self.engine.marathon.authority.put(AuthorityItem(source['id'], AuthorityState.TOMBSTONED, 1))
        with self.assertRaises(PolicyError):
            self.engine.enterprise.dispatch('בדיקת עבר', 'מקור שיצא משימוש', [source['id']],
                                            'operations', idempotency_key='retired-source')

    def test_queued_work_cannot_fetch_source_retired_after_dispatch(self):
        from danidin.supersession import AuthorityItem, AuthorityState
        (self.settings.fixtures_dir / 'retired.txt').write_text('historical input', encoding='utf-8')
        source = self.engine.create_source('fixture://retired.txt')
        mission = self.engine.create_mission('בדיקת ביטול', 'מקור שהיה פעיל', [source['id']])
        self.engine.marathon.authority.put(AuthorityItem(source['id'], AuthorityState.TOMBSTONED, 1))
        for _ in range(6):
            if not self.engine.run_once():
                break
        self.assertEqual(self.engine.store.one('SELECT count(*) n FROM findings')['n'], 0)
        self.assertEqual(self.engine.store.one('SELECT status FROM missions WHERE id=?', (mission['id'],))['status'], 'FAILED')


class MarathonAPITests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from danidin.api import create_app
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = Settings(Path(self.temp.name), models=(), embedding_model='')
        self.engine = Engine(Store(self.settings), self.settings)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(
            app=create_app(self.settings, self.engine), client=('127.0.0.1', 30000)),
            base_url='http://127.0.0.1:7475')
        self.addAsyncCleanup(self.client.aclose)

    async def test_new_routes_require_owner_session_and_csrf(self):
        response = await self.client.get('/api/v1/manager/status')
        self.assertEqual(response.status_code, 401)
        from danidin.ui_bootstrap import issue
        login = await self.client.post('/api/bootstrap', json={'nonce': issue(self.settings)})
        self.assertEqual(login.status_code, 200)
        self.assertEqual((await self.client.post('/api/v1/manager/automations', json={})).status_code, 403)
        self.client.headers['x-csrf-token'] = login.json()['csrf']
        installed = await self.client.post('/api/v1/manager/automations', json={})
        self.assertEqual(installed.status_code, 200, installed.text)
        self.assertEqual(len(installed.json()), 5)
        status = await self.client.get('/api/v1/manager/status')
        self.assertEqual(status.json()['manager'], 'דני־דין')
        self.assertFalse(status.json()['global_done_allowed'])

    async def test_dashboard_has_only_canonical_public_manager(self):
        page = await self.client.get('/')
        self.assertEqual(page.status_code, 200)
        self.assertNotIn('הילה', page.text)
        self.assertIn('מרכז החברה', page.text)
        self.assertIn('/static/company.js', page.text)
