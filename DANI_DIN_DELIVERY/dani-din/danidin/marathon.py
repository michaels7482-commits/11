"""Five durable maintenance loops, integrated with existing evidence and schedules."""
from __future__ import annotations

import json
from .storage import canonical_json, now, uid

LOOPS = (
    ('manager', 0, 'ניהול ותעדוף'),
    ('recovery', 15, 'חיבורים והתאוששות'),
    ('execution', 30, 'תור הביצוע'),
    ('quality', 45, 'בקרת איכות'),
    ('learning', 55, 'למידה ושיפור'),
)
REQUIRED_SURFACES = (
    'source_integrity', 'clean_install', 'regression', 'acceptance', 'no_false_done',
    'device_identity', 'remote_quota_loss', 'evidence', 'restart_recovery',
    'rollback', 's22', 'windows', 'browser_security', 'supersession',
    'concurrency', 'external_ai', 'storage', 'security', 'user_ux',
    'zero_spend', 'independent_review',
)


class MarathonRuntime:
    def __init__(self, engine):
        from .stability_os import StabilityState, CoverageSurface, SurfaceState
        from .supersession import SupersessionRegistry
        from .device_fleet import FleetGate
        self.engine, self.store = engine, engine.store
        self.stability = StabilityState(store=self.store)
        self.authority = SupersessionRegistry(store=self.store)
        self.fleet = FleetGate(store=self.store)
        # Required gates cannot disappear because only an easy local surface was registered.
        for surface in REQUIRED_SURFACES:
            if surface not in self.stability.surfaces:
                self.stability.register(CoverageSurface(
                    surface, SurfaceState.WAITING, (),
                    'Run the applicable check and attach verified evidence before closing this gate'))
        with self.store.connect() as c:
            c.executescript('''
            CREATE TABLE IF NOT EXISTS marathon_loops(
                name TEXT PRIMARY KEY, schedule_id TEXT UNIQUE NOT NULL);
            CREATE TABLE IF NOT EXISTS marathon_runs(
                dispatch_key TEXT PRIMARY KEY, loop_name TEXT NOT NULL,
                status TEXT NOT NULL, lease_until REAL NOT NULL,
                result_json TEXT, evidence_id TEXT, receipt_id TEXT);
            ''')

    def install_loops(self):
        """Install one scheduler skeleton; repetitions preserve existing schedules."""
        # Reuse the enterprise file lock across workers and Store instances.
        with self.engine.enterprise._mutation_lock(), self.store.lock:
            for name, minute, title in LOOPS:
                row = self.store.one('SELECT schedule_id FROM marathon_loops WHERE name=?', (name,))
                if row:
                    self.engine.scheduler.get(row['schedule_id'])
                    continue
                # Reconcile a crash between schedule creation and registry insertion.
                candidates = [s for s in self.engine.scheduler.list()
                              if s['metadata'].get('marathon_loop') == name]
                if len(candidates) > 1:
                    raise RuntimeError('Conflicting automation identities require review')
                schedule = candidates[0] if candidates else self.engine.scheduler.create(
                    title, 'בדיקה מקומית מתועדת; אין אישור לפעולה חיצונית',
                    kind='cron', cron=f'{minute} * * * *', timezone='Asia/Jerusalem',
                    missed_run_policy='coalesce', metadata={'marathon_loop': name},
                )
                with self.store.connect() as c:
                    c.execute('INSERT OR IGNORE INTO marathon_loops VALUES(?,?)', (name, schedule['id']))
            self.stability.assert_no_automation_sprawl(len(self.loop_status()))
        return self.loop_status()

    def loop_status(self):
        return [self.engine.scheduler.get(row['schedule_id'])
                for row in self.store.all('SELECT schedule_id FROM marathon_loops ORDER BY name')]

    def status(self):
        counts = {r['status']: r['n'] for r in self.store.all(
            'SELECT status,count(*) n FROM jobs GROUP BY status')}
        return {
            'manager': 'דני־דין', 'release_state': 'SOURCE_CANDIDATE_TARGET_PENDING',
            'global_done_allowed': self.stability.global_done_allowed(),
            'automation_count': len(self.loop_status()), 'queue': counts,
            'departments': len(self.engine.enterprise.departments()),
            'zero_spend': self.engine.status()['zero_spend'],
            'external_targets': {name: ('VERIFIED_TARGET_EVIDENCE'
                if self.stability.surfaces[name].state.value == 'PASS' else 'TARGET_PENDING')
                for name in ('windows', 's22', 'external_ai')},
            'sync_scope': 'Explicitly registered source events; no unseen chat/device access',
        }

    def _observe(self, name):
        e = self.engine
        if name == 'manager':
            return {'projects': len(e.manager.list_projects()),
                    'ready_missions': self.store.all(
                        "SELECT id,priority FROM missions WHERE status='READY' ORDER BY priority DESC,created_at LIMIT 6"),
                    'pending_owner_gates': len(e.gates.pending())}
        if name == 'recovery':
            recovered = e.recover()
            schedules = e.scheduler.reconcile()
            return {'recovered': recovered, 'schedules': schedules,
                    'runtime_marker_present': e.continuity.marker.exists(),
                    'event_integrity': self.store.verify_events()['ok']}
        if name == 'execution':
            # The existing run_once worker executes the next job after this dispatch.
            # This loop audits the real queue without recursively launching a worker.
            return {'dispatch_mode': 'existing_single_worker',
                    'ready_jobs': self.store.one("SELECT count(*) n FROM jobs WHERE status IN ('PENDING','RETRY')")['n'],
                    'dead_letters': len(e.detectives.deadletters())}
        if name == 'quality':
            with self.store.connect() as c:
                database = c.execute('PRAGMA integrity_check').fetchone()[0]
                foreign_keys = len(c.execute('PRAGMA foreign_key_check').fetchall())
            observed = {'database': database, 'foreign_key_errors': foreign_keys,
                        'events': self.store.verify_events(), 'evidence': self.store.verify_evidence(),
                        'workflow': e.detectives.validate_workflow_graph()}
            if database != 'ok' or foreign_keys or not observed['events']['ok'] or not observed['evidence']['ok']:
                raise RuntimeError('Local integrity check failed')
            return observed
        if name == 'learning':
            return {'verified_lesson_count': len(e.enterprise.lessons()),
                    'automatic_policy_escalation': False, 'automatic_source_rewrite': False}
        raise ValueError('Unknown maintenance loop')

    def dispatch(self, schedule, dispatch):
        name = schedule.get('metadata', {}).get('marathon_loop')
        if name not in {item[0] for item in LOOPS}:
            raise ValueError('Unknown loop identity')
        binding = self.store.one('SELECT schedule_id FROM marathon_loops WHERE name=?', (name,))
        if not binding or binding['schedule_id'] != schedule['id']:
            raise ValueError('Unregistered loop schedule')
        key = dispatch['idempotency_key']
        if not isinstance(key, str) or not key or len(key) > 300:
            raise ValueError('Invalid dispatch identity')
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            previous = c.execute('SELECT * FROM marathon_runs WHERE dispatch_key=?', (key,)).fetchone()
            if previous and previous['loop_name'] != name:
                raise ValueError('Dispatch identity conflict')
            if previous and previous['status'] == 'DONE':
                result = {'receipt_id': previous['receipt_id'], 'evidence_id': previous['evidence_id']}
                if not all(x['passed'] for x in self.engine.truth.evidence_checks([previous['evidence_id']])):
                    raise RuntimeError('Prior loop evidence is damaged')
                return result
            if previous and previous['status'] == 'RUNNING' and previous['lease_until'] > now():
                raise RuntimeError('Loop already owned by another dispatch')
            c.execute('INSERT INTO marathon_runs(dispatch_key,loop_name,status,lease_until) VALUES(?,?,?,?) '
                      'ON CONFLICT(dispatch_key) DO UPDATE SET status=excluded.status,lease_until=excluded.lease_until',
                      (key, name, 'RUNNING', now() + 120))
        try:
            row = self.store.one('SELECT * FROM marathon_runs WHERE dispatch_key=?', (key,))
            if row['evidence_id']:
                evidence_id = row['evidence_id']
                payload = json.loads(row['result_json'])
            else:
                payload = {'loop': name, 'dispatch_key': key, 'observed_at': now(),
                           'scope': 'Executed local maintenance observation', 'observed': self._observe(name)}
                evidence = self.store.put_evidence(canonical_json(payload).encode(),
                                                  'MARATHON_LOOP', key, suffix='.json')
                evidence_id = evidence['id']
                self.store.execute('UPDATE marathon_runs SET result_json=?,evidence_id=? WHERE dispatch_key=?',
                                   (canonical_json(payload), evidence_id, key))
            receipt = self.engine.truth.receipt('MARATHON_LOOP', key, 'VERIFIED', payload, [evidence_id])
            self.store.execute("UPDATE marathon_runs SET status='DONE',receipt_id=? WHERE dispatch_key=?",
                               (receipt['id'], key))
            return {'receipt_id': receipt['id'], 'evidence_id': evidence_id}
        except BaseException:
            self.store.execute("UPDATE marathon_runs SET status='RETRY',lease_until=0 WHERE dispatch_key=?", (key,))
            raise
