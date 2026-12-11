#!/usr/bin/env python3
"""LokiShell: folder-selected account environments for command-line tools."""
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

from .registry import Registry, Context
from . import setup_files

VERSION = '0.9.0'
BEGIN, END = '# BEGIN lokishell', '# END lokishell'
NAME = re.compile(r'^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$')


def root():
    return Path(os.environ.get('LOKI_HOME', Path.home() / '.config/lokishell')).expanduser().absolute()


def executable():
    return str(Path(sys.argv[0]).absolute())


def write(path, text, mode=0o600):
    check_storage_path(path)
    # Readers in other shells must see either complete version, never partial JSON.
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
        output.write(text)
    try:
        temporary.chmod(mode)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def mkdir(path):
    check_storage_path(path)
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.chmod(0o700)


def check_storage_path(path):
    """Do not follow symlinks within managed storage, including ancestor directories."""
    if path.is_symlink():
        raise ValueError(f'Refusing to use a symlink: {path}')
    if path.is_relative_to(root()):
        for parent in path.parents:
            if parent.is_symlink():
                raise ValueError(f'Refusing to use linked account storage: {parent}')
            if parent == root():
                break


def profile_dir(name):
    if not NAME.fullmatch(name):
        raise ValueError('Profile names may contain letters, numbers, underscores, and hyphens.')
    for path in (root(), root() / 'profiles', root() / 'profiles' / name):
        if path.is_symlink():
            raise ValueError(f'Account storage must not be a symlink: {path}')
    return root() / 'profiles' / name


def settings():
    path = root() / 'settings.json'
    return json.loads(path.read_text()) if path.exists() else {
        'global_persona': None, 'folders': {}, 'repositories': {}}


@contextmanager
def edit_settings():
    mkdir(root())
    path = root() / '.settings.lock'
    check_storage_path(path)
    with path.open('a') as lock:
        path.chmod(0o600)
        fcntl.flock(lock, fcntl.LOCK_EX)
        value = settings()
        if not (root() / 'settings.json').exists():
            value['shell_session'] = uuid.uuid4().hex
        try:
            yield value
            write(root() / 'settings.json', json.dumps(value, indent=2) + '\n')
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def git_context():
    from .dispatch import native_command
    git = native_command(core_api(), 'git', os.environ)
    if not git:
        return None
    env = {k: v for k, v in os.environ.items() if k not in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_COMMON_DIR')}
    result = subprocess.run([git, 'rev-parse', '--path-format=absolute', '--git-common-dir', '--show-toplevel'],
                            env=env, capture_output=True, text=True)
    lines = result.stdout.splitlines()
    if result.returncode == 0 and len(lines) == 2:
        return Path(lines[0]).resolve(), Path(lines[1]).resolve()
    return None


def effective():
    """Resolve the persona for the current directory, like a version manager does per command."""
    value = settings()
    current = Path.cwd().resolve()
    # Only ask Git when a repository default could apply; launchers run on every git call.
    context = git_context() if value.get('repositories') else None
    for directory in (current, *current.parents):
        if str(directory) in value['folders']:
            persona = value['folders'][str(directory)]
            if persona is None:
                return value['global_persona'], 'global (folder override removed)', directory
            return persona, 'folder', directory
        if context and directory == context[1] and str(context[0]) in value['repositories']:
            return value['repositories'][str(context[0])], 'repository/worktree', context[1]
    return value['global_persona'], 'global', None


def read_config(name):
    path = profile_dir(name) / 'profile.json'
    if not path.is_file():
        raise ValueError(f'Profile {name!r} does not exist. Run loki create {name}.')
    return json.loads(path.read_text())


def save_config(name, config):
    write(profile_dir(name) / 'profile.json', json.dumps(config, indent=2) + '\n')
    write(profile_dir(name) / '.revision', str(time.time_ns()) + '\n')


def registry():
    return Registry(root())


def core_api():
    return sys.modules[__name__]


@contextmanager
def edit_profile(name):
    path = profile_dir(name) / '.profile.lock'
    check_storage_path(path)
    with path.open('a') as lock:
        path.chmod(0o600)
        fcntl.flock(lock, fcntl.LOCK_EX)
        value = read_config(name)
        try:
            yield value
            save_config(name, value)
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def create_profile(name):
    directory = profile_dir(name)
    mkdir(directory)
    catalog = registry()
    config = directory / 'profile.json'
    if not config.exists():
        save_config(name, {'name': name, 'tools': [], 'tool_config': {}, 'mcp_logins': {}})
    elif 'tools' not in read_config(name):
        with edit_profile(name) as value:
            value['tools'] = catalog.legacy_roots()
    catalog.prepare(core_api(), name, catalog.roots(read_config(name)))
    return directory


def baseline_environment():
    """The caller's environment. Loki never edits the shell, so there is nothing to undo."""
    return dict(os.environ)


def environment(name, tools=None):
    """Environment for one launched command: the caller's values plus that tool's persona overrides.

    Only the integrations owning the command contribute; everything else passes through untouched.
    """
    baseline = baseline_environment()
    if name is None or not tools:
        return baseline
    remove, values = registry().compose(core_api(), name, baseline, names=tools)
    return {**{key: value for key, value in baseline.items() if key not in remove}, **values}


def add(name, services, options=None):
    create_profile(name)
    catalog = registry()
    if services and services[0] == 'mcp':
        if len(services) != 3 or services[2].startswith('-'):
            raise ValueError('Use loki add mcp CLIENT SERVER_NAME.')
        tool = catalog.get(services[1])
        mcp = tool.data.get('mcp', {})
        if 'login' not in mcp:
            raise ValueError(f'{tool.id} does not define an MCP login command.')
        catalog.install(core_api(), name, [tool.id])
        Context(core_api(), tool, name, options).run(mcp['login'], extra={'server': services[2]})
        with edit_profile(name) as config:
            entries = config.setdefault('mcp_logins', {}).setdefault(tool.id, [])
            if services[2] not in entries:
                entries.append(services[2])
        return
    if not services:
        raise ValueError('Choose an integration from loki tools list.')
    for service in services:
        tool = catalog.get(service)
        login = tool.data.get('login', {})
        if 'command' not in login and 'token' not in login and 'login' not in tool.data.get('hooks', {}):
            raise ValueError(f'{service} has no login action; use loki tools install {service}.')
    catalog.install(core_api(), name, services)
    for service in services:
        tool = catalog.get(service)
        context = Context(core_api(), tool, name, options)
        print(f'Connecting {service} to {name}.', flush=True)
        login = tool.data.get('login', {})
        if 'login' in tool.data.get('hooks', {}):
            tool.call('login', context)
        elif 'token' in login:
            context.save_token(login['token'])
            report_token_check(tool, name)
        else:
            context.run(login['command'], unset=login.get('unset_env', []))
        save_config(name, read_config(name))
        print(f'{service} connected for every {name} folder.')


def report_token_check(tool, name):
    """A pasted token gets no interactive confirmation, so show what the CLI reports for it."""
    from . import identity
    row = identity.check_tool(core_api(), tool, name)
    if row['account']:
        print(f'Account: {row["account"]}')
    elif row['status'] in ('signed_in', 'configured'):
        print(identity.LABELS[row['status']] + (f' ({row["detail"]})' if row['detail'] else '') + '.')
    elif row['status'] == 'unavailable':
        print(f'Saved. {tool.data.get("cli", {}).get("command", tool.id)} is not installed, so the token '
              'was not checked.')
    elif row['status'] != 'unsupported':
        print(f'Saved, but the account check reported: {identity.LABELS[row["status"]]}. '
              f'Check the token, then rerun loki add {tool.id} or loki who.')



def block(text):
    match = re.search(r'(?m)^# BEGIN lokishell\r?\n.*?^# END lokishell(?:\r?\n|$)', text, re.S)
    if (BEGIN in text or END in text) and not match:
        raise ValueError('The LokiShell block is incomplete; leaving the file unchanged.')
    return match


def choose(explicit=None):
    if explicit:
        profile_dir(explicit)
        return explicit
    selected, _, _ = effective()
    if selected:
        return selected
    if not sys.stdin.isatty():
        raise ValueError('Choose a profile explicitly: --profile personal or --profile work.')
    value = input('Profile [personal/work, or a new name]: ').strip()
    profile_dir(value)
    return value


def bind_folder(name, no_shell=False):
    # The assignment lives only in Loki's store; project files are never touched.
    create_profile(name)
    context = git_context()
    with edit_settings() as value:
        value['folders'][str(Path.cwd().resolve())] = name
        if context and context[1] == Path.cwd().resolve():
            common, top = context
            if str(common) not in value['repositories'] or common == top / '.git':
                value['repositories'][str(common)] = name
    if not no_shell:
        install_shell()
    print(f'{Path.cwd()} → {name}')
    print(f'Logins are shared by every folder linked to {name}. Run loki add SERVICE to connect one.')


def set_global(name, no_shell=False):
    create_profile(name)
    with edit_settings() as value:
        value['global_persona'] = name
    if not no_shell:
        install_shell()
    print(f'Global persona → {name}')
    active, source, _ = effective()
    if active != name:
        print(f'This {source} continues to use {active}.')


def hook(shell):
    from .shell import hook as shell_hook
    return shell_hook(core_api(), shell)


def install_shell():
    shell = Path(os.environ.get('SHELL', '/bin/zsh')).name
    if shell not in ('zsh', 'bash'):
        raise ValueError('Automatic setup supports zsh and bash. Run loki from one of these shells.')
    from .dispatch import prepare
    catalog = registry()
    # Setup is an explicit write operation. Prepare every existing persona,
    # including disabled tools whose shared launchers may still be on PATH.
    for config_path in sorted((root() / 'profiles').glob('*/profile.json')):
        name = config_path.parent.name
        config = read_config(name)
        catalog.prepare(core_api(), name, catalog.roots(config))
        prepare(core_api(), catalog, list(dict.fromkeys([
            *catalog.roots(config), *config.get('managed_tools', [])])))
    migrate_legacy()
    home = Path.home()
    zhome = Path(os.environ.get('ZDOTDIR', home)).expanduser()
    files = [zhome / '.zshenv', zhome / '.zshrc'] if shell == 'zsh' else [home / '.bashrc', home / '.bash_profile']
    # Static text: shells start without running Loki, and nothing hooks prompts or cd.
    content = f'{BEGIN}\n{path_line()}{END}\n'
    for path in files:
        existed = path.exists()
        previous = setup_files.read(path) if existed else ''
        found = block(previous)
        updated = (previous[:found.start()] + content + previous[found.end():] if found else
                   previous + ('\n' if previous and not previous.endswith('\n') else '') + content)
        if updated != previous:
            if previous:
                backup = root() / 'backups'
                mkdir(backup)
                write(backup / f'{path.name}-{time.time_ns()}', previous)
            setup_files.write(core_api(), path, updated, previous)
            if not existed:
                with edit_settings() as value:
                    value['created_setup_files'] = list(dict.fromkeys([*value.get('created_setup_files', []), str(path)]))
    with edit_settings() as value:
        value['shell_files'] = list(dict.fromkeys([*value.get('shell_files', []), *(str(path) for path in files)]))
    print(f'Shell integration installed for {shell}. Open a fresh terminal once if this shell has not loaded it.')


def path_line():
    """Move the launcher directory to the front of PATH, after Homebrew/path_helper reorder it."""
    directory = shlex.quote(str(root() / 'bin'))
    return (f'_loki_bin={directory}; PATH=":$PATH:"; PATH="${{PATH//":$_loki_bin:"/:}}"; '
            'PATH="${PATH#:}"; PATH="${PATH%:}"; export PATH="$_loki_bin${PATH:+:$PATH}"; unset _loki_bin\n')


def remove_legacy_envrc(path):
    """Strip a pre-launcher Loki block from a project .envrc, keeping the user's own content."""
    if not path.is_file() or path.is_symlink():
        return
    text = setup_files.read(path)
    found = block(text)
    if not found:
        return
    remaining = text[:found.start()] + text[found.end():]
    if remaining.strip() or str(path) not in settings().get('created_setup_files', []):
        setup_files.write(core_api(), path, remaining, text)
        # What remains was already trusted; editing it would otherwise leave it "blocked".
        if shutil.which('direnv'):
            subprocess.run(['direnv', 'allow', str(path.parent)], capture_output=True)
    else:
        setup_files.remove(core_api(), path, text)
    with edit_settings() as value:
        value['created_setup_files'] = [item for item in value.get('created_setup_files', []) if item != str(path)]


def migrate_legacy():
    """Remove direnv-era files: project .envrc blocks and per-persona env.sh/.envrc."""
    value = settings()
    for folder in [*value.get('folders', {})]:
        remove_legacy_envrc(Path(folder) / '.envrc')
    for directory in sorted((root() / 'profiles').glob('*')):
        for name in ('env.sh', '.envrc'):
            path = directory / name
            check_storage_path(path)
            path.unlink(missing_ok=True)






def clean(name, globally=False):
    if not globally:
        active, source, origin = effective()
        if active != name or origin != Path.cwd().resolve():
            raise ValueError('Run clean from the linked folder or worktree root. Nothing changed.')
        remove_legacy_envrc(Path.cwd() / '.envrc')
        with edit_settings() as value:
            # This opt-out keeps repository inheritance active for the other worktrees.
            value['folders'][str(Path.cwd().resolve())] = None
        print(f'Unlinked this folder. Shared {name} logins and other folders are unchanged.')
        print('This folder now follows the global persona.')
        return
    failures = registry().cleanup(core_api(), name)
    print(f'Cleared {name} managed tool logins across all linked folders, including disabled integrations.')
    print('Restart running agents; browser/app connections and provider-side grants are separate.')
    if failures:
        raise ValueError('Some logouts need attention: '+', '.join(failures))



def key_values(items):
    values = {}
    for item in items:
        key, separator, value = item.partition('=')
        if not separator or not NAME.fullmatch(key):
            raise ValueError('Use --set KEY=VALUE with a simple setting name.')
        values[key] = value
    return values


def entrypoint():
    os.umask(0o077)
    # Launchers run on every git/gh/claude call: skip Click and the command table.
    if sys.argv[1:2] == ['_run-command'] and len(sys.argv) >= 5 and sys.argv[2] == '--home':
        from .dispatch import run
        try:
            run(core_api(), sys.argv[3], sys.argv[4], sys.argv[5:])
        except ValueError as error:
            sys.exit(f'loki: {error}')
    from .commands import main
    main(prog_name='loki')
