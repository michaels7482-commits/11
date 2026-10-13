"""Actual Chromium sandbox tests for isolated interactive fixture mode."""
from __future__ import annotations

import asyncio
import os
import shutil
import unittest

from danidin.netz_interactive import NetzPolicyError, interact_fixture, validate_actions


FIXTURE = '''<!doctype html><html lang="he"><head><title>נץ — בדיקה</title></head>
<body><button id="go" type="button">הפעל</button>
<input id="name" type="text" value=""><output id="result">ממתין</output>
<script>
  const out = document.querySelector('#result');
  document.querySelector('#go').addEventListener('click',()=>{ out.textContent = 'נלחץ'; });
  document.querySelector('#name').addEventListener('input', e => { out.textContent = 'שלום ' + e.target.value; });
</script></body></html>'''


class NetsFixtureTests(unittest.TestCase):
    def run_async(self, actions, html=FIXTURE, **kwargs):
        executable = os.environ.get("DANI_CHROMIUM_EXECUTABLE") or shutil.which("chromium") or shutil.which("chromium-browser")
        if not executable:
            self.skipTest("Verified standalone Chromium is not installed")
        return asyncio.run(interact_fixture(html, actions, executable_path=executable, owner_approved_fixture=True, **kwargs))

    def test_real_javascript_click(self):
        result = self.run_async([{"type": "click", "selector": "#go"},
                                 {"type": "read", "selector": "#result"}])
        self.assertEqual(result["actions"][-1]["text"], "נלחץ")
        self.assertTrue(result["scripts_enabled"])
        self.assertFalse(result["browser_network_allowed"])

    def test_real_fill_triggers_js_events(self):
        result = self.run_async([{"type": "fill", "selector": "#name", "value": "מיכאל"},
                                 {"type": "read", "selector": "#result"}])
        self.assertEqual(result["actions"][-1]["text"], "שלום מיכאל")
        self.assertNotIn("\"value\": \"מיכאל\"", str(result["actions"]))

    def test_no_owner_gate_refuses(self):
        with self.assertRaises(NetzPolicyError):
            asyncio.run(interact_fixture(FIXTURE, [], executable_path="/usr/bin/chromium"))

    def test_form_click_blocked(self):
        html = '<form><button id="send" type="submit">שלח</button></form>'
        with self.assertRaises(NetzPolicyError):
            self.run_async([{"type": "click", "selector": "#send"}], html=html)

    def test_no_external_link(self):
        html = '<a id="external" href="https://example.org">קישור</a>'
        with self.assertRaises(NetzPolicyError):
            self.run_async([{"type": "click", "selector": "#external"}], html=html)

    def test_invalid_selector_rejected_before_browser_launch(self):
        with self.assertRaises(NetzPolicyError):
            validate_actions([{"type": "click", "selector": "xpath=//button"}])

    def test_all_network_requests_blocked(self):
        html = '''<output id="result">ממתין</output><script>
          fetch('https://example.org/private').then(() => {
             document.querySelector('#result').textContent='דלף';
          }).catch(() => {
             document.querySelector('#result').textContent='חסום';
          });
        </script>'''
        result=self.run_async([{"type":"read","selector":"#result"}],html=html)
        self.assertEqual(result["actions"][-1]["text"], "חסום")
        self.assertGreaterEqual(result["blocked_network_requests"], 1)

    def test_websocket_refused(self):
        html = '''<output id="status">ממתין</output><script>
          try {const ws = new WebSocket("wss://example.org/socket");
          ws.onerror = () => {document.querySelector("#status").textContent="חסום"};}
          catch(e) {document.querySelector("#status").textContent="חסום";}
        </script>'''
        result = self.run_async([{"type":"read","selector":"#status"}], html=html)
        self.assertTrue(result["blocked_network_requests"] >= 1)
        self.assertNotEqual(result["actions"][-1]["text"], "דלף")

    def test_screenshot_evidence(self):
        r=self.run_async([{"type":"read","selector":"#result"}],screenshot=True)
        self.assertEqual(len(r["screenshot_sha256"]),64)
        self.assertEqual(len(r["dom_sha256"]),64)

    def test_no_sensitive_selectors(self):
        for word in ["#password", "#delete", "#credit-card"]:
            with self.subTest(word=word), self.assertRaises(NetzPolicyError):
                validate_actions([{"type":"read","selector":word}])

    def test_no_unsupported_actions(self):
        for typ in ["submit", "login", "navigate", "upload"]:
            with self.subTest(typ=typ),self.assertRaises(NetzPolicyError):
                validate_actions([{"type":typ,"selector":"#go"}])


if __name__ == "__main__":
    unittest.main()
