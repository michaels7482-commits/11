"""Task intake records observations and queues only explicit local owner work."""
import hashlib
import json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import tempfile
import unittest
from zipfile import ZipFile

from danidin.config import Settings
from danidin.engine import Engine
from danidin.policy import PolicyError
from danidin.storage import Store


WORKBOOK = Path('/workspace/attachments/f145582f-fd36-47e6-8423-baf64727c379/דני־דין × הילה — לוח יומי, מועצת AI והתקדמות.xlsx')


class TaskIntakeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = Settings(Path(self.temp.name), models=(), embedding_model='')
        self.engine = Engine(Store(self.settings), self.settings)
        from danidin.task_intake import TaskIntake
        self.intake = TaskIntake(self.engine)
        (self.settings.fixtures_dir / 'task.txt').write_text('Local documented research and checks.')
        self.source = self.engine.create_source('fixture://task.txt', license='owner-authored')

    def ingest(self, text='תעשה בדיקת מקור מקומי', event_id='chat-1', **kwargs):
        return self.intake.ingest(text, 'manual-chat', event_id, **kwargs)

    def test_exact_replay_survives_restart_without_duplicate_proposal_outbox_or_audit(self):
        first = self.ingest(device_id='laptop', chat_id='conversation', occurred_at=100)
        counts = {t: self.engine.store.one('SELECT count(*) n FROM ' + t)['n']
                  for t in ('intake_source_events', 'intake_proposals', 'intake_outbox', 'events')}
        from danidin.task_intake import TaskIntake
        restarted = TaskIntake(Engine(Store(self.settings), self.settings))
        second = restarted.ingest('תעשה בדיקת מקור מקומי', 'manual-chat', 'chat-1',
                                  device_id='laptop', chat_id='conversation', occurred_at=100)
        self.assertEqual(first['event']['id'], second['event']['id'])
        self.assertEqual(first['proposal']['id'], second['proposal']['id'])
        self.assertTrue(second['replayed'])
        for table, count in counts.items():
            self.assertEqual(self.engine.store.one('SELECT count(*) n FROM ' + table)['n'], count)
        self.assertTrue(self.engine.store.verify_events()['ok'])

    def test_concurrent_same_event_and_device_repeats_have_one_proposal(self):
        from danidin.task_intake import TaskIntake
        second = TaskIntake(Engine(Store(self.settings), self.settings))
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda intake: intake.ingest('תוסיף בדיקה', 'chat', 'same'), (self.intake, second)))
        self.assertEqual(results[0]['event']['id'], results[1]['event']['id'])
        self.assertEqual(self.intake.snapshot()['source_event_count'], 1)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda pair: pair[0].ingest('תוסיף בדיקה', 'chat', pair[1], device_id=pair[1]),
                                    ((self.intake, 'phone'), (second, 'laptop'))))
        self.assertEqual(results[0]['proposal']['id'], results[1]['proposal']['id'])
        self.assertEqual(self.intake.snapshot()['proposal_count'], 1)
        self.assertEqual(self.intake.snapshot()['source_event_count'], 3)
        self.assertTrue(self.engine.store.verify_events()['ok'])

    def test_reused_source_event_rejects_changed_text_or_provenance(self):
        self.ingest(occurred_at=100, device_id='a')
        for text, kwargs in [('תוסיף דבר אחר', {'occurred_at': 100, 'device_id': 'a'}),
                             ('תעשה בדיקת מקור מקומי', {'occurred_at': 100, 'device_id': 'b'}),
                             ('תעשה בדיקת מקור מקומי', {'occurred_at': 101, 'device_id': 'a'})]:
            with self.assertRaises(PolicyError):
                self.ingest(text, **kwargs)
        self.assertEqual(self.intake.snapshot()['source_event_count'], 1)

    def test_unknown_source_records_observation_without_live_connection_or_authority(self):
        row = self.ingest('צריך לחבר מקור חדש', source_kind='device', device_id='unknown-phone')
        self.assertEqual(row['event']['connection_status'], 'OBSERVED_INPUT_ONLY')
        self.assertFalse(row['event']['live_connection_verified'])
        self.assertEqual(row['proposal']['status'], 'PROPOSED')
        self.assertEqual(self.engine.store.one('SELECT count(*) n FROM missions')['n'], 0)
        self.assertEqual(self.engine.store.one('SELECT count(*) n FROM permissions')['n'], 0)

    def test_hebrew_english_instructions_and_speech_signals_have_bounded_priority(self):
        for number, text in enumerate(('תעשה בדיקה', 'צריך מקור', 'תוסיף ראיות', 'תמשיך בבדיקה',
                                       'Please add a local check', 'I need a source review')):
            proposal = self.ingest(text, event_id=str(number))['proposal']
            self.assertTrue(proposal['explicit_instruction'], text)
            self.assertEqual(proposal['priority'], 50)
        dissatisfied = self.ingest('לא מרוצה, צריך בדיקה טובה יותר', event_id='sad')['proposal']
        self.assertIn('TEXT_DISSATISFACTION', dissatisfied['labels'])
        self.assertNotIn('TEXT_SATISFACTION', dissatisfied['labels'])
        self.assertEqual(dissatisfied['priority'], 60)
        thanks = self.ingest('תודה, מרוצה', event_id='thanks')['proposal']
        self.assertIn('TEXT_SATISFACTION', thanks['labels'])
        self.assertFalse(thanks['explicit_instruction'])
        self.assertEqual(thanks['status'], 'PROPOSED')
        with self.assertRaises(PolicyError):
            self.intake.dispatch(thanks['id'], [self.source['id']], owner_authenticated=True)

    def test_current_hebrew_owner_imperatives_are_captured_without_auto_dispatch(self):
        actions = (
            'תעבדו לבד', 'תעבוד מול המקורות', 'תיזמו פתרון', 'תפעל עכשיו',
            'תמשיכו לעבוד', 'תבדקו את החיבור', 'תתחברו למערכת',
            'תעבירו את העבודה לבונה', 'תתקנו את השגיאה', 'תכינו את התוצר',
            'תתחילו בבדיקות', 'תטפלו במקור', 'תיצרו דו״ח בדיקות',
            'תשמרו את המצב', 'תבצעו שינוי בטוח',
        )
        for number, text in enumerate(actions):
            with self.subTest(text=text):
                proposal = self.ingest(text, event_id='owner-imperative-' + str(number))['proposal']
                self.assertTrue(proposal['explicit_instruction'])
                self.assertTrue(proposal['dispatch_eligible'])
                self.assertEqual(proposal['status'], 'PROPOSED')
                self.assertIsNone(proposal['mission_id'])
        self.assertEqual(self.engine.store.one('SELECT count(*) n FROM missions')['n'], 0)
        for number, text in enumerate((
                'לא עובד עדיין', 'עובדים לפי משמרת', 'המסמך: “תעבדו לבד”',
                '```תבצעו שינוי```', '> תעבירו לבד',
                'אין שינוי כרגע',
        )):
            proposal = self.ingest(text, event_id='owner-context-' + str(number))['proposal']
            self.assertFalse(proposal['explicit_instruction'], text)
            self.assertFalse(proposal['dispatch_eligible'], text)
        proposal = self.ingest('תעבדו לבד', event_id='document-only', source_kind='document')['proposal']
        self.assertFalse(proposal['dispatch_eligible'])
        self.assertEqual(self.engine.store.one('SELECT count(*) n FROM missions')['n'], 0)

    def test_quotes_and_source_documents_never_authorize_dispatch(self):
        for number, (text, kind) in enumerate([('"תעשה בדיקה"', 'chat'),
                                              ('המסמך אומר: “תוסיף מקור”', 'chat'),
                                              ('תעשה בדיקה', 'document'),
                                              ('תמשיך', 'workbook')]):
            proposal = self.ingest(text, event_id='quoted-' + str(number), source_kind=kind)['proposal']
            self.assertFalse(proposal['dispatch_eligible'])
            with self.assertRaises(PolicyError):
                self.intake.dispatch(proposal['id'], [self.source['id']], owner_authenticated=True)

    def test_dispatch_requires_owner_and_local_authorized_source_and_reuses_existing_engine(self):
        proposal = self.ingest()['proposal']
        with self.assertRaises(PolicyError):
            self.intake.dispatch(proposal['id'], [self.source['id']])
        with self.assertRaises(PolicyError):
            self.intake.dispatch(proposal['id'], ['unknown'], owner_authenticated=True)
        assignment = self.intake.dispatch(proposal['id'], [self.source['id']], owner_authenticated=True)
        replay = self.intake.dispatch(proposal['id'], [self.source['id']], owner_authenticated=True)
        self.assertEqual(assignment['mission_id'], replay['mission_id'])
        self.assertEqual(self.engine.store.one('SELECT count(*) n FROM missions')['n'], 1)
        self.assertEqual(self.intake.detail(proposal['id'])['status'], 'QUEUED')
        self.assertEqual(self.intake.detail(proposal['id'])['mission_id'], assignment['mission_id'])

    def test_nonlocal_and_revoked_sources_rejected_without_mission(self):
        proposal = self.ingest()['proposal']
        remote = self.engine.create_source('https://example.org/research', license='CC0', terms_checked=True)
        with self.assertRaises(PolicyError):
            self.intake.dispatch(proposal['id'], [remote['id']], owner_authenticated=True)
        self.engine.store.execute('UPDATE sources SET allowed=0 WHERE id=?', (self.source['id'],))
        with self.assertRaises(PolicyError):
            self.intake.dispatch(proposal['id'], [self.source['id']], owner_authenticated=True)
        self.assertEqual(self.engine.store.one('SELECT count(*) n FROM missions')['n'], 0)

    def test_multiple_device_events_converge_and_stale_input_cannot_override_queued_work(self):
        first = self.ingest(device_id='phone', event_id='new', occurred_at=200)
        assignment = self.intake.dispatch(first['proposal']['id'], [self.source['id']], owner_authenticated=True)
        older = self.ingest(device_id='laptop', event_id='old', occurred_at=100)
        self.assertEqual(first['proposal']['id'], older['proposal']['id'])
        detail = self.intake.detail(first['proposal']['id'])
        self.assertEqual(detail['status'], 'QUEUED')
        self.assertEqual(detail['latest_event_id'], first['event']['id'])
        self.assertEqual(detail['mission_id'], assignment['mission_id'])
        self.assertEqual(len(detail['provenance']), 2)
        self.assertEqual(self.engine.store.one('SELECT status FROM missions WHERE id=?', (assignment['mission_id'],))['status'], 'READY')

    def test_arrival_order_does_not_change_proposal_or_latest_provenance(self):
        a = self.ingest(device_id='phone', event_id='new', occurred_at=200)
        self.ingest(device_id='laptop', event_id='old', occurred_at=100)
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        from danidin.task_intake import TaskIntake
        intake = TaskIntake(Engine(settings=Settings(Path(other.name), models=(), embedding_model='')))
        intake.ingest('תעשה בדיקת מקור מקומי', 'manual-chat', 'old', device_id='laptop', occurred_at=100)
        b = intake.ingest('תעשה בדיקת מקור מקומי', 'manual-chat', 'new', device_id='phone', occurred_at=200)
        for field in ('id', 'latest_event_id', 'labels', 'priority', 'title', 'status'):
            self.assertEqual(self.intake.detail(a['proposal']['id'])[field], intake.detail(b['proposal']['id'])[field])

    def test_outbox_requires_registration_replays_until_ack_and_has_bounded_monotonic_cursor(self):
        self.ingest(event_id='one')
        self.ingest('תוסיף מקור', event_id='two')
        with self.assertRaises(ValueError):
            self.intake.pull('missing')
        self.intake.register_connector('phone')
        with self.assertRaises(ValueError):
            self.intake.acknowledge('phone', 2)
        first = self.intake.pull('phone', limit=1)
        self.assertEqual(first, self.intake.pull('phone', limit=1))
        self.assertEqual(len(first['items']), 1)
        cursor = first['items'][0]['cursor']
        self.intake.acknowledge('phone', cursor)
        with self.assertRaises(ValueError):
            self.intake.acknowledge('phone', cursor - 1)
        with self.assertRaises(ValueError):
            self.intake.acknowledge('phone', 100000)
        rest = self.intake.pull('phone')
        self.assertTrue(all(item['cursor'] > cursor for item in rest['items']))
        self.intake.register_connector('laptop')
        self.assertEqual(len(self.intake.pull('laptop')['items']), 2)

    def test_outbox_and_acknowledgement_survive_restart(self):
        self.ingest(event_id='one')
        self.intake.register_connector('local-sync')
        batch = self.intake.pull('local-sync')
        self.intake.acknowledge('local-sync', batch['items'][-1]['cursor'])
        from danidin.task_intake import TaskIntake
        again = TaskIntake(Engine(Store(self.settings), self.settings))
        self.assertEqual(again.pull('local-sync')['items'], [])
        new = again.ingest('תמשיך', 'manual-chat', 'two')
        self.assertEqual(len(again.pull('local-sync')['items']), 1)
        self.assertEqual(new['proposal']['status'], 'PROPOSED')

    def test_sensitive_text_never_persists_in_public_or_exported_payload(self):
        raw = 'צריך לבדוק password=very-private-value'
        row = self.ingest(raw)
        self.assertEqual(row['event']['content_sha256'], hashlib.sha256(raw.encode()).hexdigest())
        self.assertEqual(row['event']['text_status'], 'REDACTED_METADATA_ONLY')
        self.assertNotIn('very-private-value', json.dumps(row))
        self.assertNotIn('very-private-value', self.settings.db_path.read_bytes().decode('latin1'))
        with self.assertRaises(PolicyError):
            self.intake.export_snapshot()
        exported = self.intake.export_snapshot(owner_authenticated=True)
        self.assertNotIn('very-private-value', json.dumps(exported))
        safe = self.intake.snapshot()
        self.assertNotIn('proposals', safe)
        self.assertNotIn('title', json.dumps(safe))

    def test_export_uses_one_coherent_sqlite_read_snapshot_during_concurrent_ingest(self):
        self.ingest()
        from danidin.task_intake import TaskIntake
        writer = TaskIntake(Engine(Store(self.settings), self.settings))
        original = self.intake._detail
        wrote = []

        def detail_and_write(connection, proposal_id):
            result = original(connection, proposal_id)
            if not wrote:
                writer.ingest('תוסיף מקור שני', 'manual-chat', 'second')
                wrote.append(True)
            return result

        self.intake._detail = detail_and_write
        exported = self.intake.export_snapshot(owner_authenticated=True)
        self.assertEqual(exported['summary']['proposal_count'], len(exported['proposals']))
        self.assertEqual(exported['summary']['source_event_count'], sum(len(proposal['provenance']) for proposal in exported['proposals']))
        self.assertEqual(writer.snapshot()['proposal_count'], 2)

    def test_outbox_carries_exact_safe_snapshot_and_source_observations_are_immutable(self):
        observed = self.ingest(device_id='phone', chat_id='chat-7', occurred_at=100,
                               provenance={'message_offset': 9})
        self.intake.register_connector('sync')
        payload = self.intake.pull('sync')['items'][0]['payload']
        self.assertEqual(payload['event'], observed['event'])
        self.assertEqual(payload['proposal'], {key: value for key, value in observed['proposal'].items() if key != 'provenance'})
        self.assertEqual(payload['event']['provenance']['message_offset'], 9)
        for sql in ('UPDATE intake_source_events SET safe_text=\'changed\'', 'DELETE FROM intake_source_events'):
            with self.assertRaises(Exception):
                self.engine.store.execute(sql)

    def test_long_explicit_text_dispatches_bounded_title_and_keeps_exact_content_hash(self):
        raw = 'תעשה ' + 'בדיקה ' * 100
        proposal = self.ingest(raw)['proposal']
        self.assertLessEqual(len(proposal['title']), 200)
        self.assertEqual(proposal['provenance'][0]['content_sha256'], hashlib.sha256(raw.encode()).hexdigest())
        self.assertTrue(self.intake.dispatch(proposal['id'], [self.source['id']], owner_authenticated=True)['mission_id'])

    def test_reconcile_emits_actual_completion_and_restart_replay_is_idempotent(self):
        proposal = self.ingest()['proposal']
        assignment = self.intake.dispatch(proposal['id'], [self.source['id']], owner_authenticated=True)
        self.intake.register_connector('completion-sync')
        batch = self.intake.pull('completion-sync')
        self.intake.acknowledge('completion-sync', batch['items'][-1]['cursor'])
        for _ in range(15):
            if not self.engine.run_once():
                break
        self.assertEqual(self.engine.store.one('SELECT status FROM missions WHERE id=?', (assignment['mission_id'],))['status'], 'DONE')
        self.intake.reconcile_missions()
        updates = self.intake.pull('completion-sync')['items']
        completions = [row for row in updates if row['type'] == 'MISSION_STATUS_OBSERVED' and row['payload']['mission_status'] == 'DONE']
        self.assertEqual(len(completions), 1)
        self.assertTrue(completions[0]['payload']['completion_verified'])
        self.assertEqual(self.intake.reconcile_missions()['observed_count'], 0)
        from danidin.task_intake import TaskIntake
        again = TaskIntake(Engine(Store(self.settings), self.settings))
        self.assertEqual(again.reconcile_missions()['observed_count'], 0)
        self.assertEqual(again.detail(proposal['id'])['mission_status'], 'DONE')

    def test_reconcile_preserves_intermediate_transitions_and_blocks_invalid_done(self):
        proposal = self.ingest()['proposal']
        assignment = self.intake.dispatch(proposal['id'], [self.source['id']], owner_authenticated=True)
        self.intake.register_connector('state-sync')
        self.engine.transition_mission(assignment['mission_id'], 'ACTIVE')
        self.intake.reconcile_missions()
        self.assertEqual(self.intake.detail(proposal['id'])['mission_status'], 'ACTIVE')
        self.engine.cancel(assignment['mission_id'])
        self.intake.reconcile_missions()
        self.assertEqual(self.intake.detail(proposal['id'])['mission_status'], 'CANCELLED')
        observed = [row['payload']['mission_status'] for row in self.intake.pull('state-sync')['items'] if row['type'] == 'MISSION_STATUS_OBSERVED']
        self.assertEqual(observed[-2:], ['ACTIVE', 'CANCELLED'])
        # Simulate corrupt historical state. No unverified DONE may leave the feed.
        self.engine.store.execute("UPDATE missions SET status='DONE' WHERE id=?", (assignment['mission_id'],))
        unverified = self.intake.reconcile_missions()
        self.assertEqual(unverified['updates'][-1]['mission_status'], 'UNVERIFIED_COMPLETION')
        self.assertFalse(unverified['updates'][-1]['completion_verified'])
        self.assertEqual(self.intake.detail(proposal['id'])['mission_status'], 'UNVERIFIED_COMPLETION')
        exported = self.intake.export_snapshot(owner_authenticated=True)
        self.assertEqual(exported['mission_references'][0]['status'], 'UNVERIFIED_COMPLETION')

    def write_inbox(self, filename, payload):
        inbox = self.settings.data_dir / 'inbox'
        inbox.mkdir(exist_ok=True)
        path = inbox / filename
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
        return path

    def test_owned_inbox_autonomously_ingests_and_replays_without_modifying_input(self):
        path = self.write_inbox('phone.json', {'text': 'תעשה בדיקה', 'source_id': 'phone-capture',
                                             'event_id': 'message-1', 'device_id': 'phone'})
        original = path.read_bytes()
        result = self.intake.poll_inbox()
        self.assertEqual(result['ingested_count'], 1)
        self.assertEqual(self.intake.snapshot()['proposal_count'], 1)
        proposal = self.intake.proposals()[0]
        self.assertEqual(proposal['status'], 'PROPOSED')
        self.assertFalse(proposal['dispatch_eligible'])
        second = self.intake.poll_inbox()
        self.assertEqual(second['unchanged_count'], 1)
        self.assertEqual(self.intake.snapshot()['source_event_count'], 1)
        self.assertEqual(path.read_bytes(), original)

    def test_owned_inbox_isolates_bad_and_symlink_files_while_good_input_proceeds(self):
        good = self.write_inbox('good.json', {'text': 'Need a local source review', 'source_id': 'chat-capture',
                                            'event_id': 'message-1', 'source_kind': 'chat'})
        malformed = self.settings.data_dir / 'inbox' / 'bad.json'
        malformed.write_text('{ password=very-private-value malformed', encoding='utf-8')
        target = Path(self.temp.name) / 'outside.json'
        target.write_text(json.dumps({'text': 'תעשה פעולה זרה', 'source_id': 'external', 'event_id': 'bad'}))
        link = self.settings.data_dir / 'inbox' / 'link.json'
        link.symlink_to(target)
        result = self.intake.poll_inbox()
        self.assertEqual(result['ingested_count'], 1)
        self.assertEqual(result['error_count'], 2)
        self.assertEqual(self.intake.snapshot()['source_event_count'], 1)
        self.assertTrue(good.exists())
        self.assertNotIn('very-private-value', json.dumps(result))
        self.assertNotIn('very-private-value', self.settings.db_path.read_bytes().decode('latin1'))

    def test_inbox_restart_and_changed_event_conflict_are_durable_and_visible(self):
        path = self.write_inbox('capture.json', {'text': 'תוסיף בדיקה', 'source_id': 'captured-document',
                                               'event_id': 'row-1', 'source_kind': 'document'})
        self.intake.poll_inbox()
        from danidin.task_intake import TaskIntake
        again = TaskIntake(Engine(Store(self.settings), self.settings))
        self.assertEqual(again.poll_inbox()['unchanged_count'], 1)
        proposal = again.proposals()[0]
        with self.assertRaises(PolicyError):
            again.dispatch(proposal['id'], [self.source['id']], owner_authenticated=True)
        path.write_text(json.dumps({'text': 'תוסיף דבר אחר', 'source_id': 'captured-document',
                                    'event_id': 'row-1', 'source_kind': 'document'}))
        result = again.poll_inbox()
        self.assertEqual(result['error_count'], 1)
        self.assertEqual(result['items'][0]['status'], 'CONFLICT')
        self.assertEqual(again.snapshot()['source_event_count'], 1)
        self.assertEqual(self.engine.store.one('SELECT count(*) n FROM missions')['n'], 0)

    def test_inbox_rejects_authority_fields_large_files_and_symlink_root(self):
        self.write_inbox('authority.json', {'text': 'תעשה בדיקה', 'source_id': 'source', 'event_id': '1',
                                           'owner_authenticated': True})
        (self.settings.data_dir / 'inbox' / 'large.json').write_bytes(b' ' * 102401)
        result = self.intake.poll_inbox()
        self.assertEqual(result['error_count'], 2)
        self.assertEqual(self.intake.snapshot()['source_event_count'], 0)
        for path in (self.settings.data_dir / 'inbox').iterdir():
            path.unlink()
        (self.settings.data_dir / 'inbox').rmdir()
        (self.settings.data_dir / 'inbox').symlink_to(self.settings.fixtures_dir, target_is_directory=True)
        self.assertEqual(self.intake.poll_inbox()['inbox_status'], 'UNSAFE_INBOX_ROOT')

    def test_inbox_limit_rotates_without_starving_more_than_twentyfive_files(self):
        for number in range(30):
            self.write_inbox(str(number) + '.json', {'text': 'צריך בדיקה ' + str(number),
                                                    'source_id': 'capture', 'event_id': str(number)})
        first, second = self.intake.poll_inbox(), self.intake.poll_inbox()
        self.assertLessEqual(first['scanned_files'], 25)
        self.assertLessEqual(second['scanned_files'], 25)
        self.assertEqual(self.intake.snapshot()['source_event_count'], 30)

    def test_immutable_event_and_transactional_outbox_roll_back_together(self):
        with self.engine.store.connect() as connection:
            connection.execute("CREATE TRIGGER fail_intake_outbox BEFORE INSERT ON intake_outbox BEGIN SELECT RAISE(ABORT,'test outbox failure'); END")
        with self.assertRaises(Exception):
            self.ingest()
        self.assertEqual(self.intake.snapshot()['source_event_count'], 0)
        self.assertEqual(self.intake.snapshot()['proposal_count'], 0)
        self.assertEqual(self.engine.store.one('SELECT count(*) n FROM events WHERE type LIKE ?', ('TASK_INTAKE_%',))['n'], 0)

    def test_imported_workbook_rows_remain_proposals_and_keep_exact_row_provenance(self):
        if not WORKBOOK.exists():
            self.skipTest('Uploaded workbook is available only in this workspace')
        before = hashlib.sha256(WORKBOOK.read_bytes()).hexdigest()
        inventory = self.intake.inspect_workbook(WORKBOOK)
        self.assertEqual([(s['name'], s['data_row_count']) for s in inventory['sheets']], [('סיכום יומי', 16), ('מועצת AI', 16)])
        imported = self.intake.import_workbook(WORKBOOK)
        self.assertEqual(imported['imported_rows'], 32)
        self.assertEqual(imported['proposal_count'], 32)
        self.assertEqual(imported['workbook_sha256'], before)
        replay = self.intake.import_workbook(WORKBOOK)
        self.assertEqual(replay['replayed_rows'], 32)
        self.assertEqual(self.intake.snapshot()['proposal_count'], 32)
        self.assertEqual(self.engine.store.one('SELECT count(*) n FROM missions')['n'], 0)
        for proposal in self.intake.proposals():
            self.assertEqual(proposal['status'], 'PROPOSED')
            self.assertFalse(proposal['dispatch_eligible'])
            origin = proposal['provenance'][0]['provenance']
            self.assertEqual(origin['workbook_sha256'], before)
            self.assertIn(origin['sheet'], {'סיכום יומי', 'מועצת AI'})
            self.assertIn(origin['row'], range(2, 18))
            self.assertIn('source_ids', origin['missing_fields'])
        self.assertEqual(hashlib.sha256(WORKBOOK.read_bytes()).hexdigest(), before)

    def test_workbook_parser_rejects_external_links_macros_and_xml_entities(self):
        for member, content in [('xl/externalLinks/externalLink1.xml', b'<link/>'),
                                ('xl/vbaProject.bin', b'untrusted'),
                                ('xl/workbook.xml', b'<!DOCTYPE x [<!ENTITY secret "bad">]><x/>')]:
            path = Path(self.temp.name) / 'unsafe.xlsx'
            with ZipFile(path, 'w') as archive:
                archive.writestr(member, content)
            with self.assertRaises(ValueError):
                self.intake.inspect_workbook(path)

    def test_workbook_formula_is_ignored_and_empty_task_fields_are_reported(self):
        path = Path(self.temp.name) / 'formula.xlsx'
        with ZipFile(path, 'w') as archive:
            archive.writestr('xl/workbook.xml', '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Tasks" sheetId="1" r:id="r1"/></sheets></workbook>')
            archive.writestr('xl/_rels/workbook.xml.rels', '<Relationships><Relationship Id="r1" Target="worksheets/sheet1.xml"/></Relationships>')
            archive.writestr('xl/worksheets/sheet1.xml', '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>task</t></is></c><c r="B1" t="inlineStr"><is><t>project</t></is></c></row><row r="2"><c r="A2"><f>UNTRUSTED()</f><v>cached instruction</v></c><c r="B2" t="inlineStr"><is><t>Research</t></is></c></row></sheetData></worksheet>')
        inventory = self.intake.inspect_workbook(path)
        self.assertEqual(inventory['sheets'][0]['formula_cells_ignored'], 1)
        self.assertEqual(inventory['sheets'][0]['missing_task_rows'], [2])
        imported = self.intake.import_workbook(path)
        self.assertEqual(imported['proposal_count'], 0)
        self.assertEqual(imported['skipped_rows'][0]['reason'], 'EMPTY_TASK_FIELDS')


if __name__ == '__main__':
    unittest.main()
