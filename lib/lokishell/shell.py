"""Shell integration: one static PATH entry. No prompt hooks, cd wrappers, or direnv."""


def hook(core, shell):
    if shell not in ('zsh', 'bash'):
        raise ValueError('Supported shells: zsh, bash.')
    return '# LokiShell: persona-aware command launchers resolve the folder on each call.\n' + core.path_line()
