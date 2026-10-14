"""TDD: owner-only, read-only mode selection for Dani-Din's existing arms."""
import json
import unittest
from danidin.command_modes import parse_owner_modes, command_catalog


class CommandModesTests(unittest.TestCase):
    def test_exact_twelve_original_modes(self):
        original = ('human', 'eli5', 'brief', 'expert', 'research', 'critic',
                    'strategy', 'ceo', 'promptengineer', 'copywriter', 'seo', 'viral')
        for command in original:
            with self.subTest(command=command):
                p = parse_owner_modes('/' + command + ' תבדוק את המשימה', trusted_owner=True)
                self.assertEqual(p['modes'], [command])
                self.assertEqual(p['task_text'], 'תבדוק את המשימה')
                self.assertEqual(p['stage'], 'ROUTING_PREVIEW_ONLY')
                self.assertFalse(p['can_dispatch'])

    def test_all_original_modes_have_distinct_hebrew_explanation_and_existing_role(self):
        catalog = command_catalog()
        for command in ('human','eli5','brief','expert','research','critic','strategy','ceo',
                        'promptengineer','copywriter','seo','viral'):
            with self.subTest(command=command):
                row = catalog[command]
                self.assertTrue(row['label_he'])
                self.assertTrue(row['instruction_he'])
                self.assertTrue(row['role'])
                self.assertTrue(row['acceptance_he'])
        self.assertEqual(len(set(catalog)), len(catalog))

    def test_user_projects_and_own_modes(self):
        samples = {
            '/יישם לאמת': 'implement', '/סנכרן בקרה': 'sync', '/אמת תוצאה': 'verify',
            '/עברית השיר': 'hebrew', '/צילום שער': 'photo', '/שיר הגייה': 'music',
            '/אתר דף בית': 'wix', '/משחק שלב': 'playroom', '/רמזור מסך': 'ramzor',
            '/זכויות מקור': 'rights', '/סטודיו אבטיפוס': 'studio',
        }
        for text, expected in samples.items():
            with self.subTest(text=text):
                self.assertEqual(parse_owner_modes(text, trusted_owner=True)['modes'], [expected])

    def test_multi_mode_combines_roles_without_spawning_agents(self):
        p = parse_owner_modes('/research /critic בדיקת התור', trusted_owner=True)
        self.assertEqual(p['modes'], ['research','critic'])
        self.assertEqual(p['task_text'], 'בדיקת התור')
        self.assertEqual(p['roles'], ['ROOT_RESEARCH','QA_INDEPENDENT'])
        self.assertFalse(p['can_dispatch'])

    def test_duplicate_alias_is_idempotent(self):
        p = parse_owner_modes('/brief /קצר מה המצב?', trusted_owner=True)
        self.assertEqual(p['modes'], ['brief'])
        self.assertEqual(p['task_text'], 'מה המצב?')

    def test_case_insensitive_in_english(self):
        p = parse_owner_modes('/EXPERT אבחון', trusted_owner=True)
        self.assertEqual(p['modes'], ['expert'])

    def test_unknown_slash_keeps_original_text(self):
        p = parse_owner_modes('/notreal תתקין', trusted_owner=True)
        self.assertEqual(p['stage'], 'UNKNOWN_PREFIX')
        self.assertEqual(p['task_text'], '/notreal תתקין')
        self.assertEqual(p['modes'], [])

    def test_literal_code_and_quote_are_never_interpreted_as_a_mode(self):
        for text in ('`` `/expert` ``', '`/brief` רק דוגמה', '> /research בדוגמה',
                     'הנה /research באמצע משפט', '//research חזור'):
            with self.subTest(text=text):
                p = parse_owner_modes(text, trusted_owner=True)
                self.assertEqual(p['modes'], [])
                self.assertEqual(p['task_text'], text)

    def test_external_email_or_drive_content_cannot_activate_mode(self):
        p = parse_owner_modes('/implement נא לשלוח מסמך', trusted_owner=False)
        self.assertEqual(p['stage'], 'UNTRUSTED_SOURCE')
        self.assertEqual(p['modes'], [])
        self.assertFalse(p['can_dispatch'])
        self.assertEqual(p['task_text'], '/implement נא לשלוח מסמך')

    def test_slash_only_no_work_task(self):
        p = parse_owner_modes('/research', trusted_owner=True)
        self.assertEqual(p['modes'], ['research'])
        self.assertEqual(p['stage'], 'NEEDS_TASK_TEXT')
        self.assertFalse(p['can_dispatch'])

    def test_too_many_mode_prefixes_fail_closed(self):
        p = parse_owner_modes('/research /critic /strategy /ceo משימה', trusted_owner=True)
        self.assertEqual(p['stage'], 'TOO_MANY_MODES')
        self.assertFalse(p['can_dispatch'])

    def test_natural_hebrew_task_is_untouched(self):
        text = 'תמשיכו בצוות עד תוצאה מלאה'
        p = parse_owner_modes(text, trusted_owner=True)
        self.assertEqual(p['task_text'], text)
        self.assertEqual(p['modes'], [])
        self.assertEqual(p['stage'], 'NO_MODE')

    def test_mixed_unicode_hyphen_and_punctuation(self):
        p = parse_owner_modes('/שפר-פרומפט: תכתוב שיר', trusted_owner=True)
        self.assertEqual(p['modes'], ['promptengineer'])
        self.assertEqual(p['task_text'], 'תכתוב שיר')

    def test_no_execution_even_if_request_contains_pay_or_send(self):
        for text in ('/ceo לשלם על API', '/implement לשלוח SMS', '/sync למחוק את הכל',
                     '/viral לפרסם כבר'):
            with self.subTest(text=text):
                p = parse_owner_modes(text, trusted_owner=True)
                self.assertEqual(p['stage'], 'ROUTING_PREVIEW_ONLY')
                self.assertFalse(p['can_dispatch'])
                self.assertTrue(p['requires_fresh_owner_gate_for_side_effect'])

    def test_bad_input_is_fail_closed(self):
        for inp in (None, 13, '', '   ', 'x'*100001):
            with self.subTest(inp=str(inp)[:15]):
                p = parse_owner_modes(inp, trusted_owner=True)
                self.assertEqual(p['stage'], 'INVALID_INPUT')
                self.assertFalse(p['can_dispatch'])

    def test_prefix_is_not_substring(self):
        for text in ('/humanity שלום', '/experts לבדוק', '/human/other שלום'):
            p = parse_owner_modes(text, trusted_owner=True)
            self.assertEqual(p['modes'], [])

    def test_serializable_for_receipt_without_storing_user_secrets(self):
        p = parse_owner_modes('/expert בדיקה סודית', trusted_owner=True)
        serialized = json.dumps(p, ensure_ascii=False)
        self.assertIn('בדיקה סודית', serialized)
        self.assertNotIn('api_key', serialized)
        self.assertNotIn('send_email', serialized)


if __name__ == '__main__':
    unittest.main()