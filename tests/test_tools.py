"""Tool loading, selective environments, and third-party definitions."""
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import unittest
from unittest.mock import patch
from tests.support import LokiFixture, LOKI, ROOT, module
from lokishell.registry import Registry, Tool


def load_tests(loader, tests, pattern):
    # New integrations contribute tests only in their own directory; no central list to edit.
    for file in sorted((ROOT/'tools').glob('*/test_*.py')):
        spec=importlib.util.spec_from_file_location('tool_tests_'+file.parent.name+'_'+file.stem,file)
        integration=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(integration)
        tests.addTests(loader.loadTestsFromModule(integration))
    return tests


class ToolTests(LokiFixture):
    initial_tools=()

    def test_new_persona_does_not_change_unselected_tools(self):
        listing=json.loads(self.run_loki('tools','list','--json').stdout)
        self.assertFalse(any(tool['enabled'] for tool in listing['tools']))
        probe='import os,json; print(json.dumps({k:os.environ.get(k) for k in ["GH_TOKEN","FIREBASE_TOKEN","ANTHROPIC_API_KEY","OPENAI_API_KEY"]}))'
        values=json.loads(self.run_in_persona('personal','python3','-c',probe).stdout)
        self.assertEqual(values['GH_TOKEN'],'wrong-inherited-token')
        self.assertEqual(values['OPENAI_API_KEY'],'wrong-inherited-key')
        self.assertFalse((self.directory('personal')/'codex').exists())

    def test_selective_enable_leaves_other_personas_and_commands_untouched(self):
        self.run_loki('tools','install','github')
        self.run_loki('--profile','work','tools','install','firebase')
        (self.directory('personal')/'auth/github-token').write_text('fictional-personal')
        keys=['GH_TOKEN','GH_CONFIG_DIR','XDG_CONFIG_HOME','OPENAI_API_KEY']
        personal=json.loads(self.run_in_persona('personal','gh','loki-test-env',*keys).stdout)
        self.assertEqual(personal['GH_TOKEN'],'fictional-personal')
        self.assertEqual(personal['XDG_CONFIG_HOME'],self.env['XDG_CONFIG_HOME'])
        # work has no GitHub integration: its gh runs exactly as without Loki.
        work=json.loads(self.run_in_persona('work','gh','loki-test-env',*keys).stdout)
        self.assertEqual(work,{key:self.env.get(key) for key in keys})
        probe='import os,json; print(json.dumps({k:os.environ.get(k) for k in '+repr(keys)+'}))'
        self.assertEqual(json.loads(self.run_in_persona('personal','python3','-c',probe).stdout),
                         {key:self.env.get(key) for key in keys})

    @unittest.skipUnless(shutil.which('zsh'), 'zsh not available')
    def test_interactive_folder_switch_and_tool_removal_never_touch_the_shell(self):
        self.run_loki('tools','install','github')
        self.run_loki('--profile','work','tools','install','firebase')
        (self.directory('personal')/'auth/github-token').write_text('fictional-personal')
        dot=self.base/'tool-switch-zdot'; dot.mkdir()
        (dot/'.zshenv').write_text(self.run_loki('hook','zsh').stdout)
        script=('gh loki-test-env GH_TOKEN; cd '+str(self.projects['work'])+'; '
                'gh loki-test-env GH_TOKEN; firebase loki-test-env XDG_CONFIG_HOME; '
                +str(LOKI)+' tools remove firebase >/dev/null; firebase loki-test-env XDG_CONFIG_HOME; '
                'cd '+str(self.base)+'; gh loki-test-env GH_TOKEN; '
                'echo "{\\"shell\\": \\"$GH_TOKEN $XDG_CONFIG_HOME\\"}"')
        result=subprocess.run(['zsh','-c',script],cwd=self.projects['personal'],
                              env=dict(self.env,ZDOTDIR=str(dot)),check=True,text=True,capture_output=True)
        rows=[json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(rows,[{'GH_TOKEN':'fictional-personal'},{'GH_TOKEN':'wrong-inherited-token'},
                               {'XDG_CONFIG_HOME':str(self.directory('work')/'xdg')},
                               {'XDG_CONFIG_HOME':self.env['XDG_CONFIG_HOME']},
                               {'GH_TOKEN':'fictional-personal'},
                               {'shell':'wrong-inherited-token '+self.env['XDG_CONFIG_HOME']}])

    def test_local_tool_can_be_installed_configured_logged_in_and_cleaned_without_core_changes(self):
        definition=self.base/'acme'; definition.mkdir()
        (definition/'tool.toml').write_text('''schema_version = 1
id = "acme"
name = "Acme"
description = "Test integration contributed as one definition"
[cli]
command = "acme"
[env]
unset = ["ACME_TOKEN"]
[env.set]
ACME_CONFIG_DIR = "{profile}/acme"
ACME_REGION = "{config.region}"
[state]
directories = ["acme"]
[login]
command = ["python3", "-c", "import os; from pathlib import Path; Path(os.environ['ACME_CONFIG_DIR'], 'token').write_text('fictional')"]
[cleanup]
files = ["acme/token"]
''')
        self.run_loki('tools','install','--from',str(definition))
        self.run_loki('tools','configure','acme','--set','region=eu')
        self.run_loki('add','acme')
        self.assertEqual((self.directory('personal')/'acme/token').read_text(),'fictional')
        acme=self.fake/'acme'; acme.write_text('#!/bin/sh\nprintf "%s\\n" "$ACME_REGION"\n'); acme.chmod(0o755)
        result=self.run_in_persona('personal','acme')
        self.assertEqual(result.stdout.strip(),'eu')
        self.run_loki('tools','remove','acme')
        self.assertTrue((self.directory('personal')/'acme/token').exists())
        # A global reset also clears data for integrations that were previously disabled.
        self.run_loki('clean','--global')
        self.assertFalse((self.directory('personal')/'acme/token').exists())

    def test_disabled_tool_cleanup_still_runs_in_its_own_persona_environment(self):
        self.run_loki('tools','install','claude')
        (self.directory('personal')/'claude/.credentials.json').write_text('fictional')
        self.run_loki('tools','remove','claude')
        self.run_loki('clean','--global')
        calls=[json.loads(x) for x in (self.base/'calls.jsonl').read_text().splitlines()]
        self.assertEqual(calls[-1]['claude'],str(self.directory('personal')/'claude'))
        self.assertEqual(calls[-1]['args'],['auth','logout'])

    def test_legacy_persona_migration_preserves_existing_logins_and_tool_selection(self):
        directory=self.directory('personal')
        (directory/'gcloud').mkdir()
        saved=directory/'gcloud/credentials.db'; saved.write_text('fictional-existing')
        config=json.loads((directory/'profile.json').read_text())
        config.pop('tools')
        (directory/'profile.json').write_text(json.dumps(config))
        self.run_loki('use','personal','--global','--no-shell')
        updated=json.loads((directory/'profile.json').read_text())
        self.assertIn('codex',updated['tools'])
        self.assertIn('firebase',updated['tools'])
        self.assertEqual(saved.read_text(),'fictional-existing')

    def test_dependency_removal_and_conflicting_variables_are_rejected(self):
        self.run_loki('tools','install','firebase')
        failed=self.run_loki('tools','remove','google',check=False)
        self.assertNotEqual(failed.returncode,0)
        self.assertIn('require',failed.stderr)
        definition=self.base/'conflict'; definition.mkdir()
        (definition/'tool.toml').write_text('''schema_version=1
id="conflict"
name="Conflict"
description="Conflicting owner"
[env.set]
XDG_CONFIG_HOME="{profile}/different"
''')
        failed=self.run_loki('tools','install','--from',str(definition),check=False)
        self.assertNotEqual(failed.returncode,0)
        self.assertIn('need cli.command',failed.stderr)
        self.assertNotIn('conflict',json.loads((self.directory('personal')/'profile.json').read_text())['tools'])

    def test_invalid_definition_cannot_escape_profile_or_replace_builtin_silently(self):
        definition=self.base/'invalid'; definition.mkdir()
        file=definition/'tool.toml'
        file.write_text('''schema_version=1
id="unsafe"
name="Unsafe"
description="Bad cleanup path"
[cleanup]
directories=["../work"]
''')
        failed=self.run_loki('tools','install','--from',str(definition),check=False)
        self.assertNotEqual(failed.returncode,0)
        self.assertIn('inside a persona',failed.stderr)
        file.write_text('''schema_version=1
id="firebase"
name="Override"
description="Explicit replacement is required"
''')
        failed=self.run_loki('tools','install','--from',str(definition),check=False)
        self.assertNotEqual(failed.returncode,0)
        self.assertIn('--replace',failed.stderr)

    def test_declarative_token_login_validates_saves_privately_and_reports_status(self):
        definition=self.base/'acme'; definition.mkdir()
        (definition/'tool.toml').write_text('''schema_version = 1
id = "acme"
name = "Acme"
description = "Pasted token integration"
[cli]
command = "acme"
[env.from_file.ACME_TOKEN]
path = "auth/acme-token"
default = "loki-login-required"
[login.token]
path = "auth/acme-token"
prompt = "Acme token"
pattern = "acme_[a-z0-9]+"
''')
        self.run_loki('tools','install','--from',str(definition))
        saved=self.directory('personal')/'auth/acme-token'
        rows=lambda: {row['id']: row for row in json.loads(self.run_loki('who','--json').stdout)['tools']}
        self.assertEqual(rows()['acme']['status'],'signed_out')
        for given, message in (('', 'No Acme token received'), ('acme_bad token', 'not a valid Acme token'),
                               ('other_token', 'not a valid Acme token')):
            with self.subTest(given=given):
                failed=self.run_loki('add','acme',input=given+'\n',check=False)
                self.assertNotEqual(failed.returncode,0)
                self.assertIn(message,failed.stderr)
                if given:
                    self.assertNotIn(given,failed.stdout+failed.stderr)
                self.assertFalse(saved.exists())
        added=self.run_loki('add','acme',input='acme_fictional1\n')
        self.assertNotIn('acme_fictional1',added.stdout+added.stderr)
        self.assertEqual(saved.read_text(),'acme_fictional1\n')
        self.assertEqual(saved.stat().st_mode & 0o777,0o600)
        # No account check declared: a saved token still shows as saved credentials.
        self.assertEqual(rows()['acme']['status'],'configured')
        self.assertEqual(json.loads(self.run_loki('tools','show','acme').stdout)['login']['token']['prompt'],'Acme token')

    def test_token_login_schema_rejects_ambiguous_or_unsafe_definitions(self):
        manifest=self.base/'token.toml'
        base='schema_version=1\nid="token"\nname="Token"\ndescription="Test"\n[cli]\ncommand="token"\n'
        for login in ('[login]\ncommand=["token","login"]\n[login.token]\npath="auth/t"\nprompt="Token"',
                      '[login.token]\npath="../work/t"\nprompt="Token"',
                      '[login.token]\nprompt="Token"',
                      '[login.token]\npath="auth/t"',
                      '[login.token]\npath="auth/t"\nprompt="Token"\npattern="("',
                      '[login.token]\npath="auth/t"\nprompt="Token"\nscript="echo"'):
            with self.subTest(login=login):
                manifest.write_text(base+login)
                with self.assertRaises(ValueError):
                    Tool(manifest)

    def test_catalog_does_not_import_unselected_python_hooks(self):
        definition=self.base/'unselected'; definition.mkdir()
        (definition/'tool.toml').write_text('''schema_version=1
id="unselected"
name="Unselected"
description="A hook must not run merely because a definition exists"
[hooks]
prepare="prepare"
''')
        (definition/'adapter.py').write_text('raise RuntimeError("must not import on discovery")\n')
        with patch.dict(os.environ,self.env,clear=True):
            registry=module.registry()
            registry.import_local(module,definition)
        self.run_loki('tools','list')
        self.run_in_persona('personal','python3','-c','print("unselected hooks not loaded")')
