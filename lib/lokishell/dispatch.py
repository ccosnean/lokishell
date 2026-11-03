"""PATH launchers: resolve the persona from the working directory on every call.

Like a version manager's shim, a launcher changes nothing in the shell. It applies
the owning integration's variables to that one process, then execs the native CLI.
"""
import os
from pathlib import Path
import shlex
import sys

HEADER = '#!/bin/sh\n# LokiShell command launcher v3\n'
MARKER = b'# LokiShell command launcher'


def ensure_prepared(core, catalog, names):
    """Validate without repairing: read-only commands must not rewrite launchers."""
    for command in catalog.commands(names):
        path = core.root() / 'bin' / command
        core.check_storage_path(path)
        if not path.is_file() or not os.access(path, os.X_OK) or not path.read_text().startswith(HEADER):
            raise ValueError('Command launchers need setup. Run loki setup in your regular terminal, then retry. '
                             'No configuration was changed.')


def is_launcher(path):
    try:
        with open(path, 'rb') as file:
            return MARKER in file.read(128)
    except OSError:
        return False


def without_launchers(core, path, env=None):
    owned = str(core.root() / 'bin')
    return os.pathsep.join(part for part in path.split(os.pathsep) if part != owned)


def native_command(core, command, env):
    """Find the real executable, skipping every Loki launcher, whichever store wrote it.

    A launcher that found another launcher would recurse forever (each one resolving the
    persona with git), so the check is on file contents, not on one known directory.
    """
    for directory in env.get('PATH', os.defpath).split(os.pathsep):
        candidate = Path(directory or '.') / command
        if candidate.is_file() and os.access(candidate, os.X_OK) and not is_launcher(candidate):
            return str(candidate)
    return None


def prepare(core, catalog, names):
    commands = catalog.commands(names)
    if not commands:
        return
    directory = core.root() / 'bin'
    core.mkdir(directory)
    for command in commands:
        path = directory / command
        core.check_storage_path(path)
        # The store is baked in: launched tools see no Loki variables, and a launcher
        # always reads the store it belongs to. Prefer the interpreter Loki runs on, so a project's python3 cannot intercept a
        # `/usr/bin/env python3` shebang. If an upgrade removed it, run the entry point itself.
        python, loki = shlex.quote(sys.executable), shlex.quote(core.executable())
        arguments = ' _run-command --home ' + shlex.quote(str(core.root())) + ' ' + shlex.quote(command) + ' "$@"'
        content = (HEADER + f'if [ -x {python} ]; then exec {python} {loki}{arguments}; fi\n'
                   + f'exec {loki}{arguments}\n')
        if not path.exists() or path.read_text() != content:
            core.write(path, content, mode=0o700)


def run(core, home, command, args):
    inherited = os.environ.get('LOKI_HOME')
    os.environ['LOKI_HOME'] = home
    # An explicit LOKI_PROFILE set by the user pins a persona; Loki itself never exports one.
    persona = os.environ.get('LOKI_PROFILE') or core.effective()[0]
    env = core.baseline_environment()
    if persona:
        catalog = core.registry()
        names = catalog.commands(catalog.roots(core.read_config(persona))).get(command)
        if names:
            env = core.environment(persona, tools=names)
    if inherited is None:
        env.pop('LOKI_HOME', None)
    else:
        env['LOKI_HOME'] = inherited
    executable = native_command(core, command, env)
    if not executable:
        raise ValueError(f'Native CLI {command!r} is not installed. Install it separately.')
    os.execve(executable, [executable, *args], env)
