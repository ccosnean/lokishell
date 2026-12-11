"""Netlify gets the persona token ahead of its keychain login."""
from tests.support import LokiFixture

TOKEN = 'nfp_fictional-netlify-token'


class NetlifyTests(LokiFixture):
    initial_tools = ()

    def test_persona_token_and_account(self):
        body = '''import json, os, sys
assert sys.argv[1:] == ['api', 'getCurrentUser'] and os.environ['NETLIFY_AUTH_TOKEN'] == %r
print(json.dumps({'id': '1', 'full_name': 'Dev', 'email': 'dev@example.invalid'}, indent=2))
''' % TOKEN
        self.check_token_integration('netlify', 'netlify', 'NETLIFY_AUTH_TOKEN', TOKEN, body,
                                     'dev@example.invalid')
        self.add_token('netlify', TOKEN)
        self.assertEqual(self.environment_of('personal', 'ntl', 'NETLIFY_AUTH_TOKEN'),
                         {'NETLIFY_AUTH_TOKEN': TOKEN})
        self.stub('netlify', "import sys\nprint('Unauthorized', file=sys.stderr)\nsys.exit(1)\n")
        self.assertEqual(self.who_rows()['netlify']['status'], 'error')
