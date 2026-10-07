"""Real SQLite transaction and integer-budget tests, without providers/network."""
from __future__ import annotations

import concurrent.futures
import datetime as dt
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from danidin.config import Settings
from danidin.ledger import BudgetError, Ledger, estimate_token_cost
from danidin.storage import Store


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = Settings(Path(self.temp.name), models=(), embedding_model="")
        self.store = Store(self.settings)
        self.ledger = Ledger(self.store)

    def enable_paid(self, ceiling=100):
        return self.ledger.configure_budget("monthly", ceiling, zero_spend=False)

    def test_zero_spend_default_blocks_paid_and_survives_reinitialization(self):
        for ledger in (self.ledger, Ledger(Store(self.settings))):
            with self.assertRaises(BudgetError) as error:
                ledger.reserve("optional-cloud", "actual-configured-model", 1)
            self.assertEqual(error.exception.code, "ZERO_SPEND")
            self.assertEqual(ledger.summary()["hard_ceiling_microusd"], 0)
            self.assertTrue(ledger.summary()["zero_spend"])
        self.enable_paid(17)
        restarted = Ledger(Store(self.settings))
        self.assertFalse(restarted.summary()["zero_spend"])
        self.assertEqual(restarted.summary()["hard_ceiling_microusd"], 17)
        self.assertEqual(self.store.one("SELECT COUNT(*) n FROM budgets")["n"], 1)

    def test_local_cost_zero_retains_compute_time_and_unknown_tokens(self):
        reservation = self.ledger.reserve("local-endpoint", "installed-model", 0, local=True)
        usage = self.ledger.finalize(reservation["id"], {"input_tokens": 23, "output_tokens": 8}, latency_ms=12.5)
        self.assertEqual(usage["accounting_kind"], "LOCAL")
        self.assertEqual(usage["cost_status"], "LOCAL_ZERO")
        self.assertIsNone(usage["reported_microusd"])
        self.assertIsNone(usage["cached_tokens"])
        summary = self.ledger.summary()
        self.assertEqual(summary["month"]["charged_microusd"], 0)
        self.assertEqual(summary["month"]["latency_ms"], 12.5)
        self.assertEqual(summary["month"]["cached_tokens_known_calls"], 0)
        self.assertEqual(summary["providers"]["local-endpoint"]["input_tokens"], 23)
        with self.assertRaises(BudgetError):
            self.ledger.reserve("cloud", "paid", 10, local=True)
        with self.assertRaises(BudgetError):
            self.ledger.finalize(reservation["id"], {}, reported_microusd=2)

    def test_explicit_free_quota_has_distinct_truthful_accounting(self):
        reservation = self.ledger.reserve("free-quota-provider", "configured-free-model", 0, free=True)
        usage = self.ledger.finalize(reservation["id"], {}, latency_ms=20)
        self.assertEqual(usage["accounting_kind"], "CONFIGURED_FREE_QUOTA")
        self.assertEqual(usage["cost_status"], "FREE_QUOTA_ZERO")
        self.assertEqual(usage["charged_microusd"], 0)
        self.assertIsNone(usage["input_tokens"])
        with self.assertRaises(BudgetError):
            self.ledger.reserve("paid-commercial", "configured-model", 1)

    def test_reservations_enforce_monthly_mission_and_project_limits(self):
        self.enable_paid(100)
        self.ledger.configure_budget("mission:mission-a", 40, zero_spend=False)
        self.ledger.configure_budget("project:project-a", 60, zero_spend=False)
        first = self.ledger.reserve("cloud", "model", 30, mission_id="mission-a", project_id="project-a")
        with self.assertRaises(BudgetError):
            self.ledger.reserve("cloud", "model", 11, mission_id="mission-a", project_id="project-a")
        self.ledger.reserve("cloud", "model", 30, mission_id="mission-b", project_id="project-a")
        with self.assertRaises(BudgetError):
            self.ledger.reserve("cloud", "model", 1, mission_id="mission-c", project_id="project-a")
        self.ledger.reserve("cloud", "model", 40, mission_id="mission-d", project_id="project-b")
        with self.assertRaises(BudgetError):
            self.ledger.reserve("cloud", "model", 1)
        self.assertEqual(self.ledger.summary()["month"]["charged_microusd"], 100)
        self.ledger.finalize(first["id"], {"input_tokens": 10}, reported_microusd=20)
        self.ledger.reserve("cloud", "model", 10, mission_id="mission-a", project_id="project-a")
        self.assertTrue(self.store.verify_events()["ok"])

    def test_concurrent_writers_cannot_overspend_shared_sqlite_ceiling(self):
        self.enable_paid(17)
        # Separate Store instances deliberately avoid sharing an in-process lock.
        ledgers = [Ledger(Store(self.settings)) for _ in range(12)]
        barrier = threading.Barrier(len(ledgers))

        def attempt(ledger):
            barrier.wait(timeout=5)
            try:
                return ledger.reserve("cloud", "configured-model", 3)["id"]
            except BudgetError:
                return None

        with concurrent.futures.ThreadPoolExecutor(max_workers=len(ledgers)) as executor:
            results = list(executor.map(attempt, ledgers))
        self.assertEqual(sum(result is not None for result in results), 5)
        self.assertEqual(self.ledger.summary()["month"]["charged_microusd"], 15)
        self.assertEqual(self.store.one("SELECT COUNT(*) n FROM reservations")["n"], 5)
        self.assertTrue(self.store.verify_events()["ok"])

    def test_paid_unknown_and_cancelled_results_retain_charge(self):
        self.enable_paid(20)
        first = self.ledger.reserve("cloud", "model", 10)
        uncertain = self.ledger.finalize(first["id"], {"input_tokens": 5}, reported_microusd=None)
        self.assertEqual(uncertain["cost_status"], "ESTIMATED_UNKNOWN")
        self.assertEqual(uncertain["charged_microusd"], 10)
        self.assertIsNone(uncertain["reported_microusd"])
        second = self.ledger.reserve("cloud", "model", 10)
        cancelled = self.ledger.release(second["id"])
        self.assertEqual(cancelled["status"], "UNCERTAIN")
        self.assertEqual(cancelled["charged_microusd"], 10)
        with self.assertRaises(BudgetError):
            self.ledger.reserve("cloud", "model", 1)
        self.assertEqual(Ledger(Store(self.settings)).summary()["month"]["uncertain_microusd"], 20)
        released = self.ledger.release(second["id"], confirmed_no_charge=True, reason="provider confirmed no execution")
        self.assertEqual(released["status"], "RELEASED")
        self.assertEqual(released["charged_microusd"], 0)
        actual = self.ledger.finalize(first["id"], {"input_tokens": 5}, reported_microusd=7)
        self.assertEqual(actual["cost_status"], "REPORTED")
        self.assertEqual(self.ledger.summary()["month"]["charged_microusd"], 7)

    def test_finalization_is_idempotent_and_overruns_are_recorded_honestly(self):
        self.enable_paid(10)
        reservation = self.ledger.reserve("cloud", "model", 10)
        first = self.ledger.finalize(reservation["id"], {"input_tokens": 40}, reported_microusd=12)
        second = self.ledger.finalize(reservation["id"], {"input_tokens": 40}, reported_microusd=12)
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(self.store.one("SELECT COUNT(*) n FROM usage_ledger")["n"], 1)
        self.assertEqual(self.ledger.summary()["month"]["charged_microusd"], 12)
        self.assertTrue(self.ledger.summary()["budgets"][0]["over_ceiling"])
        with self.assertRaises(BudgetError):
            self.ledger.reserve("cloud", "model", 1)
        with self.assertRaises(BudgetError):
            self.ledger.finalize(reservation["id"], {"input_tokens": 40}, reported_microusd=0)
        with self.assertRaises(BudgetError):
            self.ledger.release(reservation["id"], confirmed_no_charge=True)

    def test_lowering_budget_or_enabling_zero_spend_blocks_subsequent_calls(self):
        self.enable_paid(100)
        self.ledger.reserve("cloud", "model", 20)
        self.enable_paid(10)
        with self.assertRaises(BudgetError):
            self.ledger.reserve("cloud", "model", 1)
        self.ledger.configure_budget("monthly", 100)
        with self.assertRaises(BudgetError) as error:
            self.ledger.reserve("cloud", "model", 1)
        self.assertEqual(error.exception.code, "ZERO_SPEND")
        self.ledger.reserve("local", "installed", 0, local=True)

    def test_integer_estimates_round_up_and_cache_savings_round_down(self):
        self.assertEqual(estimate_token_cost(1, 0, 1, 0), 1)
        self.assertEqual(estimate_token_cost(1_000_000, 2_000_000, 3_000_000, 7_000_000,
                                            cached_tokens=500_000, cached_microusd_per_million=1_000_000), 16_000_000)
        with self.assertRaises(ValueError):
            estimate_token_cost(1, 0, 1, 0, cached_tokens=2)
        self.enable_paid(10)
        reservation = self.ledger.reserve("cloud", "model", 10)
        result = self.ledger.finalize(reservation["id"], {
            "input_tokens": 8, "output_tokens": 2, "cached_tokens": 3,
            "input_microusd_per_million": 1_000_001, "cached_microusd_per_million": 500_000,
        }, reported_microusd=7)
        self.assertEqual(result["cache_savings_microusd"], 1)
        summary = self.ledger.summary()
        self.assertEqual(summary["month"]["cache_savings_microusd"], 1)
        self.assertEqual(summary["models"]["cloud:model"]["cached_tokens"], 3)
        self.assertEqual(summary["today"]["reported_microusd"], 7)

    def test_invalid_money_and_unknown_paid_costs_fail_closed(self):
        self.enable_paid(100)
        for value in (-1, 1.1, True, "1", 2**63):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.ledger.configure_budget("monthly", value, zero_spend=False)
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.ledger.reserve("cloud", "model", value)
        for value in (None, 0):
            with self.subTest(value=value), self.assertRaises(BudgetError) as error:
                self.ledger.reserve("cloud", "model", value)
            self.assertEqual(error.exception.code, "COST_UNKNOWN")
        with self.assertRaises(ValueError):
            self.ledger.configure_budget("mission:", 10)
        with self.assertRaises(ValueError):
            self.ledger.configure_budget("monthly", 10, zero_spend="false")
        reservation = self.ledger.reserve("cloud", "model", 1)
        with self.assertRaises(ValueError):
            self.ledger.finalize(reservation["id"], {"input_tokens": -1})
        with self.assertRaises(ValueError):
            self.ledger.finalize(reservation["id"], {}, latency_ms=float("nan"))

    def test_month_rollover_keeps_uncertain_previous_month_charge_reserved(self):
        self.enable_paid(10)
        january = dt.datetime(2026, 1, 31, 23, 59, tzinfo=dt.timezone.utc).timestamp()
        february = dt.datetime(2026, 2, 1, 0, 1, tzinfo=dt.timezone.utc).timestamp()
        with patch("danidin.ledger.time.time", return_value=january):
            reservation = self.ledger.reserve("cloud", "model", 10)
            self.ledger.release(reservation["id"])
        with patch("danidin.ledger.time.time", return_value=february):
            with self.assertRaises(BudgetError):
                self.ledger.reserve("cloud", "model", 1)
            summary = self.ledger.summary()
            self.assertEqual(summary["month_key"], "2026-02")
            self.assertEqual(summary["month"]["uncertain_microusd"], 10)
            self.ledger.release(reservation["id"], confirmed_no_charge=True)
            self.ledger.reserve("cloud", "model", 10)

    def test_audit_mutation_failure_rolls_back_financial_mutation(self):
        self.enable_paid(10)
        def fail_audit(*args, **kwargs):
            raise RuntimeError("Injected audit failure")

        with patch.object(self.ledger, "_audit", side_effect=fail_audit):
            with self.assertRaises(RuntimeError):
                self.ledger.reserve("cloud", "model", 10)
        self.assertEqual(self.store.one("SELECT COUNT(*) n FROM reservations")["n"], 0)
        reservation = self.ledger.reserve("cloud", "model", 10)
        with patch.object(self.ledger, "_audit", side_effect=fail_audit):
            with self.assertRaises(RuntimeError):
                self.ledger.finalize(reservation["id"], {}, reported_microusd=7)
        self.assertEqual(self.store.one("SELECT COUNT(*) n FROM usage_ledger")["n"], 0)
        self.assertEqual(self.store.one("SELECT status FROM reservations WHERE id=?", (reservation["id"],))["status"], "RESERVED")
        self.assertTrue(self.store.verify_events()["ok"])


if __name__ == "__main__":
    unittest.main()
