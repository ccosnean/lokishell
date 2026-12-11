"""Both Vercel executables get the persona token instead of the saved login."""
from tests.support import LokiFixture

TOKEN = 'fictional-vercel-token'


class VercelTests(LokiFixture):
    initial_tools = ()

    def test_persona_token_and_account(self):
        body = '''import os, sys
assert sys.argv[1:] == ['whoami'] and os.environ['VERCEL_TOKEN'] == %r
print('dev-user')
''' % TOKEN
        self.check_token_integration('vercel', 'vercel', 'VERCEL_TOKEN', TOKEN, body, 'dev-user')
        self.add_token('vercel', TOKEN)
        self.assertEqual(self.environment_of('personal', 'vc', 'VERCEL_TOKEN'), {'VERCEL_TOKEN': TOKEN})
