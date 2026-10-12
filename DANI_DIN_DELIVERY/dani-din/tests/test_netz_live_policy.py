"""Netz online-JS safety preflight tests; NOT a browser E2E demonstration."""
import itertools
from dataclasses import replace
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parents[1]))
from danidin.netz_live_policy import (OwnerBrowserGrant, is_allowed_request, safe_fulfil_status,
                                      browser_isolation_contract)

NOW=1770000000
GOOD=OwnerBrowserGrant('example.com','s001','public_js_preview',NOW+120,True)


class NetzLiveGateTests(unittest.TestCase):
    def test_public_js_preview_is_only_approved_mode(self):
        self.assertTrue(is_allowed_request('https://example.com/guide','GET','document',GOOD,now=NOW))
        self.assertFalse(is_allowed_request('https://example.com/guide','GET','document',
                                            replace(GOOD,scope='owner_mutation'),now=NOW))

    def test_no_login_payment_credentials_personal_profile(self):
        paths=['/login','/checkout','/delete-account','/admin','/upload','/password','/oauth','/api/token',
               '/private','/publish','/תשלום','/מחיקה','/send']
        for p in paths:
            with self.subTest(p=p):
                self.assertFalse(is_allowed_request('https://example.com'+p,'GET','document',GOOD,now=NOW))
        for f in ('login_allowed','submit_allowed','personal_profile','use_cdp','external_payments'):
            with self.subTest(f=f):
                self.assertFalse(is_allowed_request('https://example.com/', 'GET', 'document',
                                                    replace(GOOD,**{f:True}),now=NOW))

    def test_domains_methods_and_internal_blocked(self):
        bad=['http://example.com/','https://evil.com/','https://example.com.evil.com/',
             'https://127.0.0.1/','https://localhost/','file:///etc/passwd',
             'https://user:pass@example.com/','https://example.com:9000/','https://example.com/?token=1',
             'https://example.com/%61dmin','https://example.com/#fragment']
        for url in bad:
            with self.subTest(url=url):
                self.assertFalse(is_allowed_request(url,'GET','document',GOOD,now=NOW))
        for method in ('POST','DELETE','PUT','PATCH','OPTIONS','TRACE','CONNECT','get'):
            self.assertFalse(is_allowed_request('https://example.com/','{}'.format(method),'document',GOOD,now=NOW))

    def test_expired_or_unverified_and_unsafe_response(self):
        self.assertFalse(is_allowed_request('https://example.com','GET','document',replace(GOOD,expiry=NOW),now=NOW))
        self.assertFalse(is_allowed_request('https://example.com','GET','document',replace(GOOD,verified=False),now=NOW))
        self.assertTrue(safe_fulfil_status(200,'text/html; charset=utf8',50))
        for status in (0,201,301,302,307,308,401,500):
            self.assertFalse(safe_fulfil_status(status,'text/html',5))
        self.assertFalse(safe_fulfil_status(200,'application/octet-stream',5))
        self.assertFalse(safe_fulfil_status(200,'text/html',2000001))

    def test_isolation_requires_all_safety_controls(self):
        base=dict(personal_profile=False,remote_debugging_port=False,chromium_sandbox=True,
                  offline=True,service_workers='block',downloads=False,owned_ephemeral_dir=True,playwright_route=True)
        self.assertTrue(browser_isolation_contract(**base))
        for k,v in [('personal_profile',True),('remote_debugging_port',True),('chromium_sandbox',False),
                    ('offline',False),('service_workers','allow'),('downloads',True),('owned_ephemeral_dir',False),
                    ('playwright_route',False)]:
            self.assertFalse(browser_isolation_contract(**{**base,k:v}))

    def test_1024_url_method_scope_combinations(self):
        """Ten switches exercise the public page approval boundary."""
        checked=0
        for bits in itertools.product((False,True),repeat=10):
            good_scheme,good_host,good_method,scope,verified,fresh,no_payment,no_profile,resource,clean_path=bits
            grant=replace(GOOD,scope='public_js_preview' if scope else 'owner_mutation',
                          verified=verified,expiry=NOW+120 if fresh else NOW,
                          external_payments=not no_payment,personal_profile=not no_profile)
            url=('https://' if good_scheme else 'http://') + ('example.com' if good_host else 'evil.com') + ('/guide' if clean_path else '/delete')
            result=is_allowed_request(url,'GET' if good_method else 'POST',
                                      'document' if resource else 'websocket',grant,now=NOW)
            self.assertEqual(result,all(bits),bits)
            checked+=1
        self.assertEqual(checked,1024)


if __name__=='__main__':
    unittest.main()
