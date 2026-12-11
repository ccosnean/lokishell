"""flyctl configuration and login live in the persona's FLY_CONFIG_DIR."""
from tests.support import LokiFixture


class FlyTests(LokiFixture):
    initial_tools = ()

    def test_both_executables_use_the_persona_directory_and_ignore_inherited_tokens(self):
        self.env.update(FLY_ACCESS_TOKEN='wrong-inherited', FLY_API_TOKEN='wrong-inherited')
        self.run_loki('tools', 'install', 'fly')
        expected = {'FLY_CONFIG_DIR': str(self.directory('personal') / 'fly'),
                    'FLY_ACCESS_TOKEN': None, 'FLY_API_TOKEN': None}
        for command in ('fly', 'flyctl'):
            with self.subTest(command=command):
                self.assertEqual(self.environment_of('personal', command, *expected), expected)
        self.stub('fly', '''import os, sys
assert sys.argv[1:] == ['auth', 'login'] and os.environ['FLY_CONFIG_DIR'].endswith('/profiles/personal/fly')
''')
        self.run_loki('add', 'fly')

    def test_account_check_and_cleanup(self):
        self.run_loki('tools', 'install', 'fly')
        fly = self.directory('personal') / 'fly'
        self.stub('fly', "raise SystemExit('no saved token: must not run')\n")
        self.assertEqual(self.who_rows()['fly']['status'], 'signed_out')
        (fly / 'config.yml').write_text('access_token: ""\nauto_update: true\n')
        self.assertEqual(self.who_rows()['fly']['status'], 'signed_out')
        (fly / 'config.yml').write_text('access_token: fo1_fictional\nauto_update: true\n')
        self.stub('fly', "import sys\nassert sys.argv[1:] == ['auth', 'whoami']\nprint('dev@example.invalid')\n")
        row = self.who_rows()['fly']
        self.assertEqual((row['status'], row['account']), ('signed_in', 'dev@example.invalid'))
        self.stub('fly', "import sys\nsys.exit(1)\n")
        self.assertEqual(self.who_rows()['fly']['status'], 'error')
        (fly / 'state.yml').write_text('wire_guard_state: {}\n')
        self.run_loki('clean', '--global')
        self.assertFalse((fly / 'config.yml').exists())
        self.assertTrue((fly / 'state.yml').exists())
