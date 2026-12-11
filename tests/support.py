"""Disposable tool/persona fixtures available to integration contributors."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
LOKI = ROOT / 'bin/loki'
sys.path.insert(0, str(ROOT / 'lib'))
from lokishell import cli as module
from lokishell.dispatch import is_launcher


def catalog_commands():
    commands = set()
    for path in (ROOT / 'tools').glob('*/tool.toml'):
        cli = tomllib.loads(path.read_text()).get('cli', {})
        commands.update([cli['command'], *cli.get('commands', [])] if cli else [])
    return commands


def native_path():
    """The developer's PATH without any installed Loki launcher directory (e.g. a real install)."""
    commands = catalog_commands()
    return os.pathsep.join(part for part in os.environ['PATH'].split(os.pathsep)
                           if not any(is_launcher(Path(part or '.') / name) for name in commands))


class LokiFixture(unittest.TestCase):
    initial_tools = ('firebase', 'gcloud', 'adc', 'github', 'claude', 'codex')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='lokishell-test-')
        self.base = Path(self.temp.name).resolve()
        self.store = self.base / 'profiles-home'
        self.fake = self.base / 'fake-bin'
        self.fake.mkdir()
        self.env = dict(os.environ, LOKI_HOME=str(self.store), DIRENV_CONFIG=str(self.base / 'direnv'),
                        XDG_CONFIG_HOME=str(self.base / 'outside-xdg'),
                        CLOUDSDK_CONFIG=str(self.base / 'outside-google'),
                        GH_CONFIG_DIR=str(self.base / 'outside-gh'),
                        CLAUDE_CONFIG_DIR=str(self.base / 'outside-claude'),
                        CODEX_HOME=str(self.base / 'outside-codex'),
                        XDG_DATA_HOME=str(self.base / 'data'), XDG_CACHE_HOME=str(self.base / 'cache'),
                        PATH=str(self.fake)+os.pathsep+native_path(), GH_TOKEN='wrong-inherited-token',
                        FIREBASE_TOKEN='wrong-inherited-token', ANTHROPIC_API_KEY='wrong-inherited-key',
                        OPENAI_API_KEY='wrong-inherited-key', CODEX_SQLITE_HOME='/wrong/sqlite',
                        CLOUDSDK_AUTH_ACCESS_TOKEN='wrong-inherited-token',
                        GOOGLE_APPLICATION_CREDENTIALS='/wrong/adc', FAKE_LOG=str(self.base / 'calls.jsonl'))
        for key in ('ZDOTDIR', 'BASH_ENV', 'ENV', 'LOKI_ENV_STATE', 'LOKI_PROFILE', 'LOKI_SHIM_PATH',
                    'LOKI_ENV_APPLIED', 'LOKI_PYTHON', 'LOKI_EXECUTABLE', 'GIT_CONFIG_GLOBAL', 'GIT_CONFIG_COUNT'):
            self.env.pop(key, None)
        for name in ('firebase', 'gcloud', 'claude', 'codex', 'gh'):
            script = self.fake / name
            script.write_text('''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
name=Path(sys.argv[0]).name
if sys.argv[1:2]==['loki-test-env']:
 print(json.dumps({key:os.environ.get(key) for key in sys.argv[2:]}))
 sys.exit(0)
if name=='gh':
 assert sys.argv[1:5]==['auth','token','--hostname','github.com'], sys.argv
 print('fictional-github-token')
else:
 with open(os.environ['FAKE_LOG'],'a') as f:
  f.write(json.dumps({'tool':name,'args':sys.argv[1:],'profile':os.environ.get('LOKI_PROFILE'),
                     'claude':os.environ.get('CLAUDE_CONFIG_DIR'),'codex':os.environ.get('CODEX_HOME'),
                     'adc':os.environ.get('GOOGLE_APPLICATION_CREDENTIALS')})+'\\n')
 if os.environ.get('FAIL_TOOL')==name: sys.exit(9)
''')
            script.chmod(0o700)
        self.projects = {}
        self.run_loki('use', 'personal', '--global', '--no-shell')
        for name in ('personal', 'work', 'personal-two'):
            project = self.base / name
            project.mkdir()
            self.projects[name] = project
            self.run_loki('use', name.split('-')[0], '--no-shell', cwd=project)
        for persona in ('personal', 'work'):
            if self.initial_tools:
                self.run_loki('--profile', persona, 'tools', 'install', *self.initial_tools)


    def tearDown(self):
        self.temp.cleanup()


    def run_loki(self, *args, cwd=None, env=None, check=True, input=None):
        return subprocess.run([str(LOKI), *args], cwd=cwd or self.projects.get('personal', self.base),
                              env=env or self.env, text=True, capture_output=True, check=check, input=input)


    def directory(self, name):
        return self.store / 'profiles' / name


    def stub(self, name, body):
        """A fake native CLI on PATH; body is Python run by the test interpreter."""
        script = self.fake / name
        script.write_text('#!' + sys.executable + '\n' + body)
        script.chmod(0o700)


    def environment_of(self, persona, command, *names):
        """Values a launched command receives, read by a stub through the real launcher."""
        self.stub(command, 'import json, os, sys\nprint(json.dumps({k: os.environ.get(k) for k in sys.argv[1:]}))\n')
        return json.loads(self.run_in_persona(persona, command, *names).stdout)


    def add_token(self, tool, token, persona='personal'):
        """Run loki add with the token piped on stdin, as a script would."""
        return self.run_loki('--profile', persona, 'add', tool, input=token + '\n')


    def who_rows(self, persona='personal'):
        result = json.loads(self.run_loki('--profile', persona, 'who', '--json').stdout)
        return {row['id']: row for row in result['tools']}


    def check_token_integration(self, tool, command, variable, token, who_body=None, account=None,
                                cleared=()):
        """Shared guarantees for integrations that pass a pasted persona token in one variable.

        who_body is the stub CLI used by the account check once the token is saved.
        """
        for name in (variable, *cleared):
            self.env[name] = 'wrong-inherited-credential'
        names = (variable, *cleared)
        placeholder = {variable: 'loki-login-required', **{name: None for name in cleared}}
        self.run_loki('tools', 'install', tool)
        self.assertEqual(self.environment_of('personal', command, *names), placeholder)
        # No saved token: signed out, without starting the CLI or falling back to its own login.
        self.stub(command, 'raise SystemExit("must not run without a saved token")\n')
        self.assertEqual(self.who_rows()[tool]['status'], 'signed_out')

        if who_body:
            self.stub(command, who_body)
        added = self.add_token(tool, token)
        self.assertNotIn(token, added.stdout + added.stderr)
        if account:
            self.assertIn('Account: ' + account, added.stdout)
        spec = tomllib.loads((ROOT / 'tools' / tool / 'tool.toml').read_text())['login']['token']
        saved = self.directory('personal') / spec['path']
        self.assertEqual(saved.read_text().strip(), token)
        self.assertEqual(saved.stat().st_mode & 0o777, 0o600)
        row = self.who_rows()[tool]
        self.assertEqual(row['account'], account, row)
        self.assertNotIn(token, json.dumps(row))

        self.assertEqual(self.environment_of('personal', command, *names),
                         {variable: token, **{name: None for name in cleared}})
        self.assertEqual(self.environment_of('work', command, *names),
                         {name: 'wrong-inherited-credential' for name in names})
        shell = self.run_in_persona('personal', sys.executable, '-c',
                                    'import os, sys; print(os.environ[sys.argv[1]])', variable)
        self.assertEqual(shell.stdout.strip(), 'wrong-inherited-credential')

        self.run_loki('clean', '--global')
        self.assertFalse(saved.exists())
        self.assertEqual(self.environment_of('personal', command, *names), placeholder)
        return row


    def run_in_persona(self, persona, *args, cwd=None, env=None, check=True, input=None):
        """Run like an integrated shell would: launchers first on PATH, persona pinned explicitly."""
        env = dict(env or self.env)
        env['PATH'] = str(self.store / 'bin') + os.pathsep + env['PATH']
        env['LOKI_PROFILE'] = persona
        return subprocess.run(list(args), cwd=cwd or self.projects.get('personal', self.base), env=env,
                              text=True, capture_output=True, check=check, input=input)
