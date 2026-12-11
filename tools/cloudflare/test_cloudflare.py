"""Wrangler gets the persona API token; higher-priority global keys are cleared."""
import json

from tests.support import LokiFixture

TOKEN = 'fictional-cloudflare-token'


class CloudflareTests(LokiFixture):
    initial_tools = ()

    def test_persona_token_and_account(self):
        body = '''import json, os, sys
assert sys.argv[1:] == ['whoami', '--json'] and os.environ['CLOUDFLARE_API_TOKEN'] == %r
assert 'CLOUDFLARE_API_KEY' not in os.environ and 'CLOUDFLARE_EMAIL' not in os.environ
print(json.dumps({'loggedIn': True, 'authType': 'User API Token', 'email': 'dev@example.invalid',
                  'accounts': [{'name': 'Example', 'id': 'NEVER-PRINT-ACCOUNT'}],
                  'tokenPermissions': ['workers:write']}, indent=2))
''' % TOKEN
        row = self.check_token_integration('cloudflare', 'wrangler', 'CLOUDFLARE_API_TOKEN', TOKEN, body,
                                           'dev@example.invalid',
                                           cleared=('CLOUDFLARE_API_KEY', 'CLOUDFLARE_EMAIL', 'CF_API_TOKEN'))
        self.assertNotIn('NEVER-PRINT-ACCOUNT', json.dumps(row))

    def test_account_tokens_and_rejected_tokens(self):
        self.add_token('cloudflare', TOKEN)
        self.stub('wrangler', "print('{\"loggedIn\": true, \"authType\": \"Account API Token\"}')\n")
        row = self.who_rows()['cloudflare']
        self.assertEqual((row['status'], row['account'], row['detail']), ('signed_in', None, 'Account API Token'))
        self.stub('wrangler', "import sys\nprint('{\"loggedIn\": false}')\nsys.exit(1)\n")
        self.assertEqual(self.who_rows()['cloudflare']['status'], 'signed_out')
