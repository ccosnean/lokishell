"""glab gets the persona token, sent only to the persona's configured host."""
from tests.support import LokiFixture

TOKEN = 'glpat-fictional-gitlab-token'


class GitLabTests(LokiFixture):
    initial_tools = ()

    def test_persona_token_host_and_account(self):
        body = '''import os, sys
assert sys.argv[1:] == ['api', 'user', '--jq', '.username'] and os.environ['GITLAB_TOKEN'] == %r
assert os.environ['GITLAB_HOST'] == 'gitlab.com'
print('dev-user')
''' % TOKEN
        self.check_token_integration('gitlab', 'glab', 'GITLAB_TOKEN', TOKEN, body, 'dev-user',
                                     cleared=('GITLAB_ACCESS_TOKEN', 'OAUTH_TOKEN', 'GITLAB_API_HOST'))

    def test_self_managed_host_is_a_persona_setting(self):
        self.env['GITLAB_HOST'] = 'inherited.example.invalid'
        self.run_loki('tools', 'install', 'gitlab')
        self.assertEqual(self.environment_of('personal', 'glab', 'GITLAB_HOST'), {'GITLAB_HOST': 'gitlab.com'})
        self.run_loki('tools', 'configure', 'gitlab', '--set', 'host=gitlab.example.invalid')
        self.assertEqual(self.environment_of('personal', 'glab', 'GITLAB_HOST'),
                         {'GITLAB_HOST': 'gitlab.example.invalid'})
        self.assertEqual(self.environment_of('work', 'glab', 'GITLAB_HOST'),
                         {'GITLAB_HOST': 'inherited.example.invalid'})
