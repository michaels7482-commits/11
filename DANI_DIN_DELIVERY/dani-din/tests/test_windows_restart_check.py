"""Isolated XML contract: optional recovery trigger on the *same* task, not a daemon."""
from __future__ import annotations

import importlib.util
from datetime import datetime
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "generate_service.py"
SPEC = importlib.util.spec_from_file_location("v101_generate_service_recovery_test", SCRIPT)
generator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(generator)
NS = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}


def xml_for(minutes=0):
    data = generator.windows_task(Path("C:/v101/.venv/Scripts/python.exe"),
                                  Path("C:/v101/config/service.env.json"),
                                  restart_check_minutes=minutes)
    return ET.fromstring(data)


class WindowsRestartCheckTests(unittest.TestCase):
    def test_legacy_default_still_logon_only(self):
        root = xml_for()
        self.assertEqual(len(root.findall("t:Triggers/t:LogonTrigger", NS)), 1)
        self.assertIsNone(root.find("t:Triggers/t:CalendarTrigger", NS))

    def test_opt_in_single_daily_repetition(self):
        root = xml_for(15)
        self.assertEqual(len(root.findall("t:Triggers/t:LogonTrigger", NS)), 1)
        calendars = root.findall("t:Triggers/t:CalendarTrigger", NS)
        self.assertEqual(len(calendars), 1)
        cal = calendars[0]
        self.assertEqual([x.tag.rsplit("}", 1)[-1] for x in cal],
                         ["Enabled", "StartBoundary", "Repetition", "ScheduleByDay"])
        self.assertEqual(cal.find("t:Repetition/t:Interval", NS).text, "PT15M")
        self.assertEqual(cal.find("t:Repetition/t:Duration", NS).text, "P1D")
        self.assertEqual(cal.find("t:Repetition/t:StopAtDurationEnd", NS).text, "false")
        self.assertEqual(cal.find("t:ScheduleByDay/t:DaysInterval", NS).text, "1")

    def test_reuses_one_existing_exec_and_owner(self):
        root = xml_for(15)
        self.assertEqual(root.find("t:Settings/t:MultipleInstancesPolicy", NS).text, "IgnoreNew")
        self.assertEqual(root.find("t:Settings/t:StartWhenAvailable", NS).text, "true")
        self.assertEqual(root.find("t:Settings/t:RunOnlyIfNetworkAvailable", NS).text, "false")
        self.assertIsNone(root.find("t:Settings/t:WakeToRun", NS))
        self.assertEqual(root.find("t:Principals/t:Principal/t:LogonType", NS).text, "InteractiveToken")
        self.assertEqual(root.find("t:Principals/t:Principal/t:RunLevel", NS).text, "LeastPrivilege")
        self.assertEqual(len(root.findall("t:Actions/t:Exec", NS)), 1)
        self.assertEqual(len(root.findall("t:Principals/t:Principal", NS)), 1)
        action = root.find("t:Actions/t:Exec/t:Arguments", NS).text
        self.assertIn("service_runner.py", action)
        self.assertNotIn("desktop-commander", action.lower())

    def test_first_restart_trigger_is_future_aligned(self):
        """Creation at 16:07 should schedule a future check, not midnight in the past."""
        root = xml_for(15)
        start_text = root.find("t:Triggers/t:CalendarTrigger/t:StartBoundary", NS).text
        start = datetime.fromisoformat(start_text)
        delay = (start - datetime.now()).total_seconds()
        self.assertGreater(delay, -2)
        self.assertLessEqual(delay, 15 * 60 + 2)
        self.assertEqual(start.second, 0)
        self.assertEqual(start.minute % 15, 0)

    def test_allowed_30_minute_interval(self):
        root = xml_for(30)
        self.assertEqual(root.find("t:Triggers/t:CalendarTrigger/t:Repetition/t:Interval", NS).text,
                         "PT30M")

    def test_unknown_intervals_refuse(self):
        for value in (-1, 1, 5, 45, 60):
            with self.subTest(value=value), self.assertRaises(ValueError):
                xml_for(value)


if __name__ == "__main__":
    unittest.main()
