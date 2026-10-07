"""Executed contracts for coverage, authority and caller-declared device routing."""
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest

from danidin.config import Settings
from danidin.storage import Store


class DurableCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = Settings(Path(self.temp.name), models=(), embedding_model='')
        self.store = Store(self.settings)

    def evidence(self):
        return self.store.put_evidence(b'Executed acceptance output: checks complete.', 'TEST', 'test')


class StabilityContracts(DurableCase):
    def module(self):
        try:
            from danidin.stability_os import StabilityState, CoverageSurface, SurfaceState
        except ImportError:
            self.fail('durable stability contracts are not implemented')
        return StabilityState, CoverageSurface, SurfaceState

    def test_empty_coverage_cannot_be_global_done(self):
        State, _, _ = self.module()
        state = State(store=self.store)
        self.assertFalse(state.global_done_allowed())
        with self.assertRaisesRegex(RuntimeError, 'GLOBAL_DONE_BLOCKED'):
            state.assert_global_done()

    def test_pass_requires_nonempty_existing_evidence(self):
        State, Surface, Status = self.module()
        state = State(store=self.store)
        for refs in ((), ('missing',)):
            with self.subTest(refs=refs), self.assertRaises(ValueError):
                state.register(Surface('core', Status.PASS, refs))
        self.assertFalse(state.global_done_allowed())

    def test_pass_revalidates_tampered_evidence(self):
        State, Surface, Status = self.module()
        record = self.evidence()
        state = State(store=self.store)
        state.register(Surface('core', Status.PASS, (record['id'],)))
        state.assert_global_done()
        self.assertTrue(state.global_done)
        (self.settings.evidence_dir / record['path']).write_bytes(b'tampered')
        self.assertFalse(state.global_done_allowed())
        self.assertFalse(state.global_done)

    def test_surface_and_global_done_survive_restart(self):
        State, Surface, Status = self.module()
        evidence = self.evidence()['id']
        state = State(store=self.store)
        state.register(Surface('core', Status.PASS, (evidence,)))
        state.assert_global_done()
        restarted = State(store=Store(self.settings))
        self.assertEqual(restarted.surfaces['core'].evidence, (evidence,))
        self.assertTrue(restarted.global_done)
        restarted.register(Surface('desktop', Status.WAITING, next_action='Connect real device'))
        self.assertFalse(state.global_done_allowed())
        self.assertFalse(State(store=self.store).global_done)

    def test_automation_sprawl_and_invalid_counts_are_blocked(self):
        State, _, _ = self.module()
        state = State(store=self.store)
        state.assert_no_automation_sprawl(5)
        for count in (6, -1, True, 1.5):
            with self.subTest(count=count), self.assertRaises((RuntimeError, ValueError)):
                state.assert_no_automation_sprawl(count)
        with self.assertRaises(ValueError):
            State(fixed_automation_count=22)

    def test_expansion_requires_explicit_owner_and_survives_restart(self):
        State, _, _ = self.module()
        state = State(store=self.store)
        for context in ({}, {'principal': 'worker', 'authorized': True, 'reason': 'request'}):
            with self.assertRaises(ValueError):
                state.authorize_automation_expansion(6, owner_context=context)
        state.authorize_automation_expansion(6, owner_context={'principal': 'master', 'authorized': True, 'reason': 'Owner approves sixth loop'})
        State(store=self.store).assert_no_automation_sprawl(6)
        with self.assertRaises(RuntimeError):
            state.assert_no_automation_sprawl(7)

    def test_recurring_lesson_requires_guard_regression_and_intact_evidence(self):
        State, _, _ = self.module()
        state = State(store=self.store)
        record = self.evidence()
        with self.assertRaises(ValueError):
            state.recurring_issue_contract('loop', fix='Bound retry', regression='test_retry', evidence=('missing',))
        lesson = state.recurring_issue_contract('loop', fix='Bound retry', regression='test_retry', evidence=(record['id'],), guard='max_attempts <= 3')
        self.assertEqual(lesson['guard'], 'max_attempts <= 3')
        restarted = State(store=self.store)
        self.assertEqual(restarted.recurring_issue('loop'), lesson)
        (self.settings.evidence_dir / record['path']).write_bytes(b'tampered')
        with self.assertRaisesRegex(RuntimeError, 'EVIDENCE'):
            restarted.recurring_issue('loop')

    def test_surface_rejects_blank_names_and_unknown_states(self):
        _, Surface, Status = self.module()
        for name, state in ((' ', Status.OPEN), ('core', 'imaginary')):
            with self.assertRaises(ValueError):
                Surface(name, state)

    def test_global_done_blocks_a_tampered_audit_chain(self):
        State, Surface, Status = self.module()
        state = State(store=self.store)
        state.register(Surface('core', Status.PASS, (self.evidence()['id'],)))
        self.store.event('EXECUTED_CHECK', {'passed': True})
        state.assert_global_done()
        with self.store.connect() as conn:
            conn.execute('DROP TRIGGER events_no_update')
            conn.execute("UPDATE events SET payload_json='{}'")
        self.assertFalse(state.global_done_allowed())
        self.assertFalse(state.global_done)

    def test_recurring_lesson_cannot_remain_guarded_after_contract_tamper(self):
        State, _, _ = self.module()
        state = State(store=self.store)
        state.recurring_issue_contract('loop', fix='Limit retries', guard='max_attempts <= 3', regression='test_retry', evidence=(self.evidence()['id'],))
        self.store.execute("UPDATE marathon_lessons SET guard='' WHERE issue_id='loop'")
        with self.assertRaisesRegex(RuntimeError, 'CONTRACT'):
            state.recurring_issue('loop')


class AuthorityContracts(DurableCase):
    def module(self):
        try:
            from danidin.supersession import SupersessionRegistry, AuthorityItem, AuthorityState
        except ImportError:
            self.fail('durable authority contracts are not implemented')
        return SupersessionRegistry, AuthorityItem, AuthorityState

    def test_registry_survives_restart_and_unknown_fails_closed(self):
        Registry, Item, State = self.module()
        registry = Registry([Item('current', State.ACTIVE, 1)], store=self.store)
        restarted = Registry(store=Store(self.settings))
        self.assertEqual(restarted.require_active('current'), registry.require_active('current'))
        with self.assertRaisesRegex(RuntimeError, 'UNKNOWN_AUTHORITY'):
            restarted.require_active('unknown')

    def test_stale_revision_is_blocked_despite_newer_timestamp(self):
        Registry, Item, State = self.module()
        registry = Registry([Item('core', State.ACTIVE, 3, verified_at=10)], store=self.store)
        with self.assertRaisesRegex(ValueError, 'STALE'):
            registry.put(Item('core', State.ACTIVE, 2, verified_at=20))

    def test_equal_revision_conflict_is_blocked(self):
        Registry, Item, State = self.module()
        item = Item('core', State.ACTIVE, 2)
        registry = Registry([item], store=self.store)
        registry.put(item)
        with self.assertRaisesRegex(ValueError, 'CONFLICT'):
            registry.put(Item('core', State.HISTORY, 2, verified_at=5))

    def test_stale_instance_cannot_overwrite_durable_newer_authority(self):
        Registry, Item, State = self.module()
        stale = Registry(store=self.store)
        fresh = Registry(store=self.store)
        fresh.put(Item('core', State.ACTIVE, 5))
        with self.assertRaisesRegex(ValueError, 'STALE'):
            stale.put(Item('core', State.ACTIVE, 4))

    def test_tombstone_cannot_silently_reactivate(self):
        Registry, Item, State = self.module()
        registry = Registry([Item('old', State.TOMBSTONED, 1)], store=self.store)
        with self.assertRaisesRegex(ValueError, 'TOMBSTONE'):
            registry.put(Item('old', State.ACTIVE, 2))
        with self.assertRaises(RuntimeError):
            Registry(store=self.store).require_active('old')

    def test_constructor_validates_all_items_and_duplicate_conflicts(self):
        Registry, Item, State = self.module()
        for args in ((' ', State.ACTIVE, 1), ('key', 'unknown', 1), ('key', State.ACTIVE, -1), ('key', State.ACTIVE, True), ('key', State.ACTIVE, 1, 0, float('nan'))):
            with self.subTest(args=args), self.assertRaises(ValueError):
                Registry([Item(*args)])
        with self.assertRaisesRegex(ValueError, 'CONFLICT'):
            Registry([Item('key', State.ACTIVE, 1), Item('key', State.REVIEW, 1)])

    def test_resolution_requires_registered_and_unambiguous_active_authority(self):
        Registry, Item, State = self.module()
        left = Item('left', State.ACTIVE, 1)
        right = Item('right', State.ACTIVE, 1)
        registry = Registry([left, right])
        with self.assertRaisesRegex(RuntimeError, 'AMBIGUOUS'):
            registry.resolve(left, right)
        with self.assertRaisesRegex(RuntimeError, 'UNKNOWN_AUTHORITY'):
            registry.resolve(Item('unregistered', State.ACTIVE, 99))
        registry.put(Item('right', State.ACTIVE, 2))
        with self.assertRaisesRegex(RuntimeError, 'STALE'):
            registry.resolve(left, right)
        self.assertEqual(registry.resolve(left, registry.require_active('right')).key, 'right')


class FleetContracts(DurableCase):
    def module(self):
        try:
            from danidin.device_fleet import FleetGate, DeviceRole, Applicability, LiveIdentity
        except ImportError:
            self.fail('fleet contracts are not implemented')
        return FleetGate, DeviceRole, Applicability, LiveIdentity

    def matrix(self, role, applicability):
        _, Roles, States, _ = self.module()
        return {r: (applicability if r == role else States.NOT_APPLICABLE, 'Explicit task classification') for r in Roles}

    def test_matrix_requires_exact_roles_valid_states_and_reasons(self):
        Gate, Roles, States, _ = self.module()
        good = {r: (States.EXECUTE, 'Local checks') for r in Roles}
        Gate.validate_matrix(good)
        for matrix in ({}, {**good, 'unknown': (States.EXECUTE, 'reason')}, {**good, Roles.LAPTOP_PRIMARY: ('unknown', 'reason')}, {**good, Roles.ANDROID_S22: (States.WAITING_DEVICE, '')}):
            with self.subTest(matrix=matrix), self.assertRaises((ValueError, RuntimeError)):
                Gate.validate_matrix(matrix)

    def test_identity_rejects_blank_target_fingerprint_and_wrong_role(self):
        Gate, Roles, _, Identity = self.module()
        for args in ((Roles.LAPTOP_PRIMARY, '', 'fp'), (Roles.LAPTOP_PRIMARY, 'ssh://host', ' '), ('unknown', 'ssh://host', 'fp')):
            with self.subTest(args=args), self.assertRaises(ValueError):
                Identity(*args)
        identity = Identity(Roles.LAPTOP_PRIMARY, 'local://laptop', 'fingerprint')
        with self.assertRaisesRegex(RuntimeError, 'WRONG_DEVICE_ROLE'):
            Gate.route(Roles.DESKTOP_PROTECTED, identity, 'fingerprint')
        with self.assertRaisesRegex(RuntimeError, 'HARDWARE_IDENTITY'):
            Gate.route(Roles.LAPTOP_PRIMARY, identity, 'different')
        with self.assertRaises(ValueError):
            Gate.route(Roles.LAPTOP_PRIMARY, identity, '')

    def test_mutation_cannot_route_to_verify_waiting_or_inapplicable(self):
        Gate, Roles, States, Identity = self.module()
        identity = Identity(Roles.LAPTOP_PRIMARY, 'local://laptop', 'fingerprint')
        for state in (States.VERIFY_ONLY, States.WAITING_DEVICE, States.NOT_APPLICABLE):
            with self.subTest(state=state), self.assertRaises(RuntimeError):
                Gate().authorize_action('task', Roles.LAPTOP_PRIMARY, self.matrix(Roles.LAPTOP_PRIMARY, state), identity, 'fingerprint', mutation=True)
        self.assertEqual(Gate().authorize_action('task', Roles.LAPTOP_PRIMARY, self.matrix(Roles.LAPTOP_PRIMARY, States.VERIFY_ONLY), identity, 'fingerprint', mutation=False), 'local://laptop')
        with self.assertRaises(ValueError):
            Gate().authorize_action(' ', Roles.LAPTOP_PRIMARY, self.matrix(Roles.LAPTOP_PRIMARY, States.EXECUTE), identity, 'fingerprint')

    def test_protected_desktop_disruption_requires_permitted_window_or_owner(self):
        Gate, Roles, _, Identity = self.module()
        identity = Identity(Roles.DESKTOP_PROTECTED, 'ssh://desktop', 'desktop-fp')
        noon = datetime(2026, 1, 6, 10, tzinfo=timezone.utc)  # 12:00 Jerusalem.
        with self.assertRaisesRegex(RuntimeError, 'PROTECTED_DESKTOP'):
            Gate.route(Roles.DESKTOP_PROTECTED, identity, 'desktop-fp', mutation=True, disruptive_ui=True, at=noon)
        window = {'start': '19:00', 'end': '22:00', 'timezone': 'Asia/Jerusalem'}
        with self.assertRaises(RuntimeError):
            Gate.route(Roles.DESKTOP_PROTECTED, identity, 'desktop-fp', mutation=True, disruptive_ui=True, at=noon, permitted_window=window)
        evening = datetime(2026, 1, 6, 18, tzinfo=timezone.utc)
        self.assertEqual(Gate.route(Roles.DESKTOP_PROTECTED, identity, 'desktop-fp', mutation=True, disruptive_ui=True, at=evening, permitted_window=window), 'ssh://desktop')
        self.assertEqual(Gate.route(Roles.DESKTOP_PROTECTED, identity, 'desktop-fp', mutation=True, disruptive_ui=True, at=noon, owner_context={'principal': 'master', 'authorized': True, 'explicit_override': True, 'reason': 'Owner requested maintenance'}), 'ssh://desktop')
        self.assertEqual(Gate.route(Roles.DESKTOP_PROTECTED, identity, 'desktop-fp', mutation=True, disruptive_ui=False), 'ssh://desktop')

    def test_declared_identity_persists_without_claiming_hardware_observed(self):
        Gate, Roles, _, Identity = self.module()
        identity = Identity(Roles.LAPTOP_PRIMARY, 'local://laptop', 'fingerprint')
        gate = Gate(store=self.store)
        gate.register_identity(identity)
        restarted = Gate(store=Store(self.settings))
        record = restarted.identity_contract(Roles.LAPTOP_PRIMARY)
        self.assertEqual(record['identity'], identity)
        self.assertEqual(record['provenance'], 'CALLER_DECLARED')
        self.assertFalse(record['hardware_observed'])

    def test_protected_window_rejects_false_timestamp_and_supports_overnight_days(self):
        Gate, Roles, _, Identity = self.module()
        identity = Identity(Roles.DESKTOP_PROTECTED, 'ssh://desktop', 'desktop-fp')
        window = {'start': '20:00', 'end': '06:00', 'timezone': 'Asia/Jerusalem', 'weekdays': [0]}
        validation_error = None
        try:
            Gate.route(Roles.DESKTOP_PROTECTED, identity, 'desktop-fp', disruptive_ui=True, permitted_window=window, at='')
        except (ValueError, RuntimeError) as exc:
            validation_error = exc
        self.assertIsInstance(validation_error, ValueError, 'Invalid supplied time must not fall back to the clock')
        # Monday's permitted overnight window extends to Tuesday before 06:00.
        tuesday_early = datetime(2026, 1, 6, 2, tzinfo=timezone.utc)
        self.assertEqual(Gate.route(Roles.DESKTOP_PROTECTED, identity, 'desktop-fp', disruptive_ui=True, permitted_window=window, at=tuesday_early), 'ssh://desktop')
        tuesday_evening = datetime(2026, 1, 6, 19, tzinfo=timezone.utc)
        with self.assertRaises(RuntimeError):
            Gate.route(Roles.DESKTOP_PROTECTED, identity, 'desktop-fp', disruptive_ui=True, permitted_window=window, at=tuesday_evening)


if __name__ == '__main__':
    unittest.main()
