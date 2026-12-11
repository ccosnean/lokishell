"""Supabase gets the persona token ahead of its shared keyring login."""
from tests.support import LokiFixture

TOKEN = 'sbp_' + '0' * 40


class SupabaseTests(LokiFixture):
    initial_tools = ()

    def test_persona_token_and_account(self):
        body = '''import os, sys
assert sys.argv[1:] == ['whoami'] and os.environ['SUPABASE_ACCESS_TOKEN'] == %r
print('  USER ID | USERNAME | EMAIL\\n  ------- | -------- | ---------------------\\n  abc     | dev      | dev@example.invalid')
''' % TOKEN
        self.check_token_integration('supabase', 'supabase', 'SUPABASE_ACCESS_TOKEN', TOKEN, body,
                                     'dev@example.invalid')

    def test_older_cli_without_whoami_reports_a_saved_token(self):
        self.stub('supabase', 'import sys\nprint(\'unknown command "whoami" for "supabase"\', file=sys.stderr)\nsys.exit(1)\n')
        self.add_token('supabase', TOKEN)
        row = self.who_rows()['supabase']
        self.assertEqual((row['status'], row['account']), ('configured', None))
        rejected = self.run_loki('add', 'supabase', input='not-a-supabase-token\n', check=False)
        self.assertIn('not a valid Supabase access token', rejected.stderr)
        self.assertEqual((self.directory('personal') / 'auth/supabase-token').read_text().strip(), TOKEN)
