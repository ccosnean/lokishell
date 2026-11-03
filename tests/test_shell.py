"""Shell integration is one static PATH line; launchers resolve the persona per command."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

from tests.support import LokiFixture, LOKI, ROOT


class ShellTests(LokiFixture):
    initial_tools = ('github',)

    def shells(self):
        for shell in ('zsh', 'bash'):
            path = shutil.which(shell)
            if path:
                yield shell, path

    def shell_args(self, shell, path, script):
        return [path, '-df', '-c', script] if shell == 'zsh' else [path, '--noprofile', '--norc', '-c', script]

    def setup_block(self, shell):
        return self.run_loki('hook', shell).stdout

    def test_block_moves_launchers_first_after_path_reordering_without_shell_state(self):
        launchers = str(self.store / 'bin')
        for shell, path in self.shells():
            with self.subTest(shell=shell):
                # Homebrew/path_helper may prepend directories after .zshenv ran the block once.
                script = (self.setup_block(shell) + 'export PATH="/opt/early:$PATH"\n' + self.setup_block(shell)
                          + 'printf "%s\\n" "$PATH"; env | grep -E "^(LOKI_|GIT_CONFIG|GH_CONFIG)" || true\n'
                          + ('print -r -- "hooks:${precmd_functions[*]}${chpwd_functions[*]}"' if shell == 'zsh'
                             else 'echo "hooks:${PROMPT_COMMAND-}$(declare -F | grep -c _loki)"') + '\n')
                result = subprocess.run(self.shell_args(shell, path, script), env=self.env, text=True,
                                        capture_output=True, check=True)
                lines = result.stdout.splitlines()
                parts = lines[0].split(os.pathsep)
                self.assertEqual(parts[0], launchers)
                self.assertEqual(parts.count(launchers), 1)
                self.assertEqual(parts[1], '/opt/early')
                # Nothing but PATH changes: no persona variables, prompt hooks, or cd wrappers.
                variables = dict(line.split('=', 1) for line in lines[1:-1])
                self.assertEqual(variables, {key: value for key, value in self.env.items() if key in variables})
                self.assertEqual(set(variables), {key for key in self.env
                                                  if key.startswith(('LOKI_', 'GIT_CONFIG', 'GH_CONFIG'))})
                self.assertEqual(lines[-1], 'hooks:' + ('' if shell == 'zsh' else '0'))

    def test_one_shell_follows_the_folder_on_each_command(self):
        self.run_loki('--profile', 'work', 'tools', 'install', 'github')
        for shell, path in self.shells():
            with self.subTest(shell=shell):
                script = (self.setup_block(shell)
                          + f'cd {self.projects["personal"]} && gh loki-test-env GH_CONFIG_DIR\n'
                          + f'cd {self.projects["work"]} && gh loki-test-env GH_CONFIG_DIR\n'
                          + f'cd {self.base} && gh loki-test-env GH_CONFIG_DIR\n'
                          + 'printf "%s\\n" "${GH_CONFIG_DIR-}"\n')
                result = subprocess.run(self.shell_args(shell, path, script), env=self.env, text=True,
                                        capture_output=True, check=True)
                lines = result.stdout.splitlines()
                seen = [json.loads(line)['GH_CONFIG_DIR'] for line in lines[:3]]
                self.assertEqual(seen, [str(self.directory('personal') / 'gh'), str(self.directory('work') / 'gh'),
                                        str(self.directory('personal') / 'gh')])
                # The shell itself still has the value it started with.
                self.assertEqual(lines[3], self.env['GH_CONFIG_DIR'])

    def test_setup_writes_static_blocks_and_migrates_direnv_era_files(self):
        home = self.base / 'shell-home'
        home.mkdir()
        project = self.projects['work']
        legacy = ('export PROJECT_KEEP=preserved\n# BEGIN lokishell\n# profile: work\n'
                  'source_env /old/env.sh\n# END lokishell\n')
        (project / '.envrc').write_text(legacy)
        created = self.projects['personal'] / '.envrc'
        created.write_text('# BEGIN lokishell\n# profile: personal\n# END lokishell\n')
        settings = json.loads((self.store / 'settings.json').read_text())
        settings['created_setup_files'] = [str(created)]
        (self.store / 'settings.json').write_text(json.dumps(settings))
        (self.directory('work') / 'env.sh').write_text('old')
        env = dict(self.env, HOME=str(home), ZDOTDIR=str(home), SHELL='/bin/zsh')
        self.run_loki('setup', env=env)
        self.assertEqual((project / '.envrc').read_text(), 'export PROJECT_KEEP=preserved\n')
        self.assertFalse(created.exists())
        self.assertFalse((self.directory('work') / 'env.sh').exists())
        for name in ('.zshenv', '.zshrc'):
            text = (home / name).read_text()
            self.assertIn(str(self.store / 'bin'), text)
            self.assertNotIn(' hook ', text)  # starting a shell never runs Loki
        # Setup is idempotent.
        before = (home / '.zshrc').read_text()
        self.run_loki('setup', env=env)
        self.assertEqual((home / '.zshrc').read_text(), before)

    def test_use_never_writes_into_the_project(self):
        project = self.base / 'fresh'
        project.mkdir()
        self.run_loki('use', 'work', '--no-shell', cwd=project)
        self.assertEqual(list(project.iterdir()), [])
        status = json.loads(self.run_loki('status', cwd=project).stdout)
        self.assertEqual((status['active_persona'], status['source']), ('work', 'folder'))


if __name__ == '__main__':
    unittest.main()
