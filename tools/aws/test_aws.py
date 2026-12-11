"""AWS CLI files live in the persona; inherited keys can't override them."""
import json
import os
import subprocess
from unittest.mock import patch

from tests.support import LokiFixture, module
from lokishell.dispatch import native_command

# The real CLI, found before LokiFixture puts its stubs on PATH.
AWS = native_command(module, 'aws', os.environ)
RECORD = '''import json, os, sys
with open(os.environ['FAKE_LOG'], 'a') as log:
    log.write(json.dumps({'args': sys.argv[1:], 'config': os.environ.get('AWS_CONFIG_FILE')}) + '\\n')
'''


class AwsTests(LokiFixture):
    initial_tools = ()

    def calls(self):
        return [json.loads(line) for line in (self.base / 'calls.jsonl').read_text().splitlines()]

    def test_persona_files_replace_inherited_credentials_but_not_profile_choice(self):
        self.env.update(AWS_ACCESS_KEY_ID='wrong-inherited', AWS_SESSION_TOKEN='wrong-inherited',
                        AWS_WEB_IDENTITY_TOKEN_FILE='/wrong/token', AWS_PROFILE='staging')
        self.run_loki('tools', 'install', 'aws')
        directory = self.directory('personal')
        names = ('AWS_CONFIG_FILE', 'AWS_SHARED_CREDENTIALS_FILE', 'AWS_LOGIN_CACHE_DIRECTORY',
                 'AWS_ACCESS_KEY_ID', 'AWS_SESSION_TOKEN', 'AWS_WEB_IDENTITY_TOKEN_FILE', 'AWS_PROFILE')
        self.assertEqual(self.environment_of('personal', 'aws', *names), {
            'AWS_CONFIG_FILE': str(directory / 'aws/config'),
            'AWS_SHARED_CREDENTIALS_FILE': str(directory / 'aws/credentials'),
            'AWS_LOGIN_CACHE_DIRECTORY': str(directory / 'aws/login/cache'),
            'AWS_ACCESS_KEY_ID': None, 'AWS_SESSION_TOKEN': None, 'AWS_WEB_IDENTITY_TOKEN_FILE': None,
            'AWS_PROFILE': 'staging'})
        self.assertEqual(self.environment_of('work', 'aws', 'AWS_CONFIG_FILE', 'AWS_ACCESS_KEY_ID'),
                         {'AWS_CONFIG_FILE': None, 'AWS_ACCESS_KEY_ID': 'wrong-inherited'})

    def test_login_methods_run_in_the_persona(self):
        self.stub('aws', RECORD)
        self.run_loki('add', 'aws')
        self.run_loki('add', 'aws', '--set', 'method=sso')
        self.run_loki('add', 'aws', '--set', 'method=keys')
        config = str(self.directory('personal') / 'aws/config')
        self.assertEqual([(call['args'], call['config']) for call in self.calls()],
                         [(['login'], config), (['configure', 'sso'], config), (['configure'], config)])
        failed = self.run_loki('add', 'aws', '--set', 'method=root', check=False)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn('method=login', failed.stderr)

    def test_identity_check_distinguishes_missing_expired_and_failed(self):
        self.run_loki('tools', 'install', 'aws')
        cases = [("print('arn:aws:iam::123456789012:user/dev')", ('signed_in', 'arn:aws:iam::123456789012:user/dev')),
                 ("import sys; print('Unable to locate credentials', file=sys.stderr); sys.exit(253)", ('signed_out', None)),
                 ("import sys; print('Token has expired and refresh failed', file=sys.stderr); sys.exit(255)", ('signed_out', None)),
                 ("import sys; print('NEVER-PRINT-SECRET', file=sys.stderr); sys.exit(255)", ('error', None))]
        for body, expected in cases:
            with self.subTest(body=body):
                self.stub('aws', 'import sys\nassert sys.argv[1:3] == ["sts", "get-caller-identity"]\n' + body + '\n')
                row = self.who_rows()['aws']
                self.assertEqual((row['status'], row['account']), expected)
                self.assertNotIn('NEVER-PRINT-SECRET', json.dumps(row))

    def test_global_clean_removes_secrets_and_keeps_profiles(self):
        self.run_loki('tools', 'install', 'aws')
        aws = self.directory('personal') / 'aws'
        (aws / 'config').write_text('[default]\nregion = eu-west-1\n')
        (aws / 'credentials').write_text('[default]\naws_access_key_id = fictional\n')
        (aws / 'login/cache/session.json').write_text('{"fictional": true}')
        self.run_loki('clean', '--global')
        self.assertFalse((aws / 'credentials').exists())
        self.assertEqual(list((aws / 'login/cache').iterdir()), [])
        self.assertEqual((aws / 'config').read_text(), '[default]\nregion = eu-west-1\n')

    def test_real_aws_cli_writes_persona_files_and_reports_missing_credentials(self):
        if not AWS:
            self.skipTest('Optional installed AWS CLI check')
        self.run_loki('tools', 'install', 'aws')
        self.env.pop('AWS_PROFILE', None)
        # Local configuration only: no credentials, no instance metadata, no request.
        self.env.update(AWS_EC2_METADATA_DISABLED='true', AWS_ACCESS_KEY_ID='wrong-inherited')
        with patch.dict(os.environ, self.env, clear=True):
            env = module.environment('personal', tools=['aws'])
        subprocess.run([AWS, 'configure', 'set', 'region', 'eu-west-1'], env=env, check=True,
                       capture_output=True, cwd=self.base, timeout=60)
        self.assertIn('region = eu-west-1', (self.directory('personal') / 'aws/config').read_text())
        # The real CLI is already on the fixture's PATH. Don't reorder PATH: bin/loki runs
        # `/usr/bin/env python3`, and AWS's directory may hold a Python without Click.
        self.assertFalse((self.fake / 'aws').exists())
        self.assertEqual(self.who_rows()['aws']['status'], 'signed_out')
