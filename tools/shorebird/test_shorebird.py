"""Each persona's Shorebird key reaches only shorebird; no fallback to the shared login."""
import json

from tests.support import LokiFixture

KEY = 'sb_api_fictional-personal-key'


class ShorebirdTests(LokiFixture):
    initial_tools = ()

    def test_persona_key_is_private_and_missing_key_fails_closed(self):
        self.env['SHOREBIRD_TOKEN'] = 'sb_api_inherited-wrong-key'
        self.run_loki('tools', 'install', 'shorebird')
        # Without a saved key Shorebird gets a value it rejects, never the shared login.
        self.assertEqual(self.environment_of('personal', 'shorebird', 'SHOREBIRD_TOKEN'),
                         {'SHOREBIRD_TOKEN': 'loki-login-required'})
        self.assertEqual(self.who_rows()['shorebird']['status'], 'signed_out')

        rejected = self.run_loki('add', 'shorebird', input='legacy-login-ci-token\n', check=False)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn('not a valid Shorebird API key', rejected.stderr)
        self.assertFalse((self.directory('personal') / 'auth/shorebird-token').exists())

        self.stub('shorebird', '''import json, os, sys
assert sys.argv[1:] == ['account', '--json'], sys.argv
assert os.environ['SHOREBIRD_TOKEN'] == %r
print('Checking for updates...')
print(json.dumps({'status': 'success', 'data': {'user': {'id': 1, 'email': 'dev@example.invalid'},
                                                'credential': 'api_key'}, 'meta': {}}))
''' % KEY)
        added = self.add_token('shorebird', KEY)
        self.assertIn('Account: dev@example.invalid', added.stdout)
        self.assertNotIn(KEY, added.stdout + added.stderr)
        saved = self.directory('personal') / 'auth/shorebird-token'
        self.assertEqual(saved.read_text().strip(), KEY)
        self.assertEqual(saved.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.who_rows()['shorebird']['account'], 'dev@example.invalid')

        # Another persona keeps its own (absent) key, and the shell keeps its own value.
        self.run_loki('--profile', 'work', 'tools', 'install', 'shorebird')
        self.assertEqual(self.environment_of('work', 'shorebird', 'SHOREBIRD_TOKEN'),
                         {'SHOREBIRD_TOKEN': 'loki-login-required'})
        self.assertEqual(self.environment_of('personal', 'shorebird', 'SHOREBIRD_TOKEN'),
                         {'SHOREBIRD_TOKEN': KEY})
        probe = self.run_in_persona('personal', 'python3', '-c', 'import os; print(os.environ["SHOREBIRD_TOKEN"])')
        self.assertEqual(probe.stdout.strip(), 'sb_api_inherited-wrong-key')

        self.run_loki('clean', '--global')
        self.assertFalse(saved.exists())

    def test_error_envelopes_are_reported_without_their_text(self):
        self.add_token('shorebird', KEY)
        failure = {'status': 'error', 'error': {'code': 'fetch_failed', 'message': 'NEVER-PRINT ' + KEY}}
        self.stub('shorebird', 'import sys\nprint(%r)\nsys.exit(70)\n' % json.dumps(failure))
        row = self.who_rows()['shorebird']
        self.assertEqual(row['status'], 'error')
        self.assertNotIn(KEY, json.dumps(row))
        failure['error']['code'] = 'precondition_failed'
        self.stub('shorebird', 'import sys\nprint(%r)\nsys.exit(67)\n' % json.dumps(failure))
        self.assertEqual(self.who_rows()['shorebird']['status'], 'signed_out')
