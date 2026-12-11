"""Azure CLI state lives in the persona's AZURE_CONFIG_DIR."""
import json

from tests.support import LokiFixture


class AzureTests(LokiFixture):
    initial_tools = ()

    def test_config_directory_login_and_shared_keychain_opt_in_is_cleared(self):
        self.env['AZURE_CORE_ENCRYPT_TOKEN_CACHE'] = 'true'
        self.env['AZURE_CONFIG_DIR'] = str(self.base / 'outside-azure')
        self.run_loki('tools', 'install', 'azure')
        names = ('AZURE_CONFIG_DIR', 'AZURE_CORE_ENCRYPT_TOKEN_CACHE')
        self.assertEqual(self.environment_of('personal', 'az', *names),
                         {'AZURE_CONFIG_DIR': str(self.directory('personal') / 'azure'),
                          'AZURE_CORE_ENCRYPT_TOKEN_CACHE': None})
        self.assertEqual(self.environment_of('work', 'az', *names),
                         {'AZURE_CONFIG_DIR': str(self.base / 'outside-azure'),
                          'AZURE_CORE_ENCRYPT_TOKEN_CACHE': 'true'})
        self.stub('az', '''import os, sys
assert sys.argv[1:] == ['login'] and os.environ['AZURE_CONFIG_DIR'].endswith('/profiles/personal/azure')
''')
        self.run_loki('add', 'azure')

    def test_account_is_read_from_the_persona_profile(self):
        self.run_loki('tools', 'install', 'azure')
        self.stub('az', "raise SystemExit('who reads the profile file')\n")
        self.assertEqual(self.who_rows()['azure']['status'], 'signed_out')
        profile = self.directory('personal') / 'azure/azureProfile.json'
        subscriptions = [{'id': 'a', 'isDefault': False, 'user': {'name': 'other@example.invalid', 'type': 'user'}},
                         {'id': 'b', 'isDefault': True, 'user': {'name': 'dev@example.invalid', 'type': 'user'}}]
        profile.write_text(json.dumps({'subscriptions': subscriptions}), encoding='utf-8-sig')
        row = self.who_rows()['azure']
        self.assertEqual((row['status'], row['account']), ('configured', 'dev@example.invalid'))
        subscriptions[1]['user'] = {'name': '00000000-0000-0000-0000-000000000000', 'type': 'servicePrincipal'}
        profile.write_text(json.dumps({'subscriptions': subscriptions}), encoding='utf-8-sig')
        self.assertEqual(self.who_rows()['azure']['detail'], 'Service principal')
        profile.write_text(json.dumps({'subscriptions': []}), encoding='utf-8-sig')
        self.assertEqual(self.who_rows()['azure']['status'], 'signed_out')

    def test_global_clean_removes_tokens_and_keeps_settings_and_extensions(self):
        self.run_loki('tools', 'install', 'azure')
        azure = self.directory('personal') / 'azure'
        for name in ('azureProfile.json', 'msal_token_cache.json', 'service_principal_entries.json'):
            (azure / name).write_text('{"fictional": true}')
        (azure / 'config').write_text('[core]\noutput = table\n')
        (azure / 'cliextensions').mkdir()
        self.run_loki('clean', '--global')
        self.assertEqual(sorted(path.name for path in azure.iterdir()), ['cliextensions', 'config'])
