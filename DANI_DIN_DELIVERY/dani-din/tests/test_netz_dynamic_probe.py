"""Repeatable offline QA: 1000 negative policy cases and one real JS click."""
from __future__ import annotations

import asyncio
from pathlib import Path
import unittest

from danidin.netz_dynamic_probe import ProbePolicy, run_local_dynamic_probe


class NetzDynamicProofTests(unittest.TestCase):
    def test_policy_defaults_fail_closed(self):
        ProbePolicy().verify()
        p = ProbePolicy()
        self.assertFalse(p.network_access or p.submit_forms or p.credentials
                         or p.downloads or p.use_personal_profile)

    def test_1000_rejected_privilege_combinations(self):
        """1000 policy attempts across 31 distinct masks; not 1000 live workflows."""
        for i in range(1000):
            mask = i % 31 + 1
            fields = dict(network_access=bool(mask & 1),
                          submit_forms=bool(mask & 2),
                          credentials=bool(mask & 4),
                          downloads=bool(mask & 8),
                          use_personal_profile=bool(mask & 16))
            with self.subTest(case=i, mask=mask), self.assertRaises(ValueError):
                ProbePolicy(**fields).verify()

    def test_arbitrary_mode_rejected(self):
        for mode in ('NETZ_LIVE_READ', 'NETZ_LIVE_ACCOUNT', 'browser-use', 'CDP_9222', ''):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                ProbePolicy(mode=mode).verify()

    def test_real_chromium_executes_local_js_and_blocks_network(self):
        try:
            import playwright  # noqa: F401
        except ImportError:
            self.skipTest('Playwright not installed in isolated test environment')
        result = asyncio.run(run_local_dynamic_probe())
        if result['status'] == 'UNAVAILABLE':
            self.skipTest(result['reason'])
        self.assertEqual(result['status'], 'PASS', result)
        self.assertTrue(result['javascript_executed'])
        self.assertTrue(result['network_blocked'])
        self.assertFalse(result['public_website_supported'])
        self.assertEqual(result['cookies_count'], 0)
        self.assertEqual(result['storage_origins_count'], 0)
        self.assertEqual(len(result['dom_sha256']), 64)
        self.assertEqual(len(result['screenshot_sha256']), 64)


if __name__ == '__main__':
    unittest.main()
