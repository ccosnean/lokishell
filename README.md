<img src="assets/lokishell-logo.png" alt="LokiShell logo" width="160" height="160">

# LokiShell

**Let your shell shapeshift personas with every `cd`.**

Automatic CLI account and environment switching by directory for **zsh and bash**. Use personal and work **GitHub, GitLab, Firebase, Google Cloud, AWS, Azure, Supabase, Vercel, Netlify, Cloudflare, Fly.io, Stripe, Shorebird, Claude Code, and Codex** accounts across projects, Git worktrees, and parallel coding agents.

Choose a global persona, override it by directory, and connect each account once. Ordinary commands such as `gh`, `firebase`, `aws`, `shorebird`, and `claude` use the selected persona.

## Install

```sh
brew install ccosnean/tap/lokishell
```

Or use curl on **macOS or Linux** with **Python 3.11+** already installed:

```sh
curl -fsSL https://raw.githubusercontent.com/ccosnean/lokishell/main/install.sh | sh
```

The curl installer verifies the release checksum and installs into `~/.local/bin/loki` with a private Python environment under `~/.local/share/lokishell/`. If needed, follow its printed `PATH` instruction. Rerun it to upgrade. For a custom location or pinned release, pass `--prefix PATH` or `--version X.Y.Z` using `sh -s --` after the pipe. Existing personas and logins are preserved.

Then choose your persona:

```sh
loki use personal --global
```

Open a new terminal once so the launcher directory is on `PATH`. Upgrading from a direnv-based release? Run `loki setup` once: it rewrites the launchers and shell block and removes Loki's old `.envrc` blocks from your projects. Homebrew installs LokiShell and its dependencies. Install the service CLIs you use separately.

## Switch personal and work accounts by directory

```sh
cd ~/projects/side-project
loki use                                # assign the global persona: personal
loki add github --user personal-user
loki add firebase

cd ~/work/acme-api
loki use work                           # create and assign work
loki add github --user work-user
loki add firebase

firebase projects:list                  # work account
gh repo list                            # work account

cd ~/projects/side-project
firebase projects:list                  # personal account
gh repo list                            # personal account
```

Personas share saved logins across their assigned folders. New personas start empty; only enabled integrations affect the environment. The GitHub integration also selects Git authentication and commit author identity.

`loki use NAME` creates missing personas. `loki use` assigns the global persona to the current folder. `loki use NAME --global` changes the default while preserving folder and worktree overrides.

## Git worktrees and parallel coding agents

Assign a persona at the repository root. New and existing worktrees inherit it automatically, including worktrees created by agents.

```sh
cd ~/work/acme-api
loki use work
loki add codex                          # connect once for the work persona

git worktree add ../acme-api-fix -b fix/login
cd ../acme-api-fix
loki status                             # work, inherited from the repository
codex                                   # work account
```

Run another agent under your personal account in a second terminal:

```sh
cd ~/projects/side-project
loki add codex                          # connect once for the personal persona
codex                                   # personal account; work agent continues
```

Override just one worktree with `loki use personal` from its root. Outside assigned directory trees and repositories, the global persona applies.

## Check current accounts

```sh
loki who                               # persona, selection source, and tool accounts
loki who --json                        # structured results for agents
loki --profile work who                # inspect work without switching this shell
```

`who` checks installed integrations with each tool's persona settings and the current directory. Its table distinguishes signed-in accounts, saved credentials, missing CLIs, and failed checks. Internal dependencies such as `google` stay hidden. Checks run concurrently with a 10-second default timeout per command; use `--timeout SECONDS` to override it.

Account details depend on the tool: Firebase reports its selected project account, gcloud reports its active account, and GitHub checks the token's owner. Claude and Codex report their login state; ADC may have saved credentials without an account email. AWS shows the caller ARN, Azure the default subscription's user, and Stripe only the kind of key saved. Saved login state does not guarantee that credentials are still valid. `who` does not sign in or switch accounts.

## Manage integrations

| Integration | Commands | How `loki add` connects the account |
| --- | --- | --- |
| [`github`](tools/github/) | `gh`, `git` | Imports a named `gh` login or asks for a token; also sets Git identity |
| [`gitlab`](tools/gitlab/) | `glab` | Personal access token, for gitlab.com or a configured host |
| [`firebase`](tools/firebase/) | `firebase` | `firebase login` |
| [`gcloud`](tools/gcloud/) | `gcloud` | `gcloud auth login` |
| [`adc`](tools/adc/) | `gcloud` | `gcloud auth application-default login` |
| [`aws`](tools/aws/) | `aws` | `aws login`, or `--set method=sso` / `method=keys` |
| [`azure`](tools/azure/) | `az` | `az login` |
| [`fly`](tools/fly/) | `fly`, `flyctl` | `fly auth login` |
| [`supabase`](tools/supabase/) | `supabase` | Personal access token |
| [`vercel`](tools/vercel/) | `vercel`, `vc` | Access token |
| [`netlify`](tools/netlify/) | `netlify`, `ntl` | Personal access token |
| [`cloudflare`](tools/cloudflare/) | `wrangler` | API token |
| [`stripe`](tools/stripe/) | `stripe` | Secret or restricted API key |
| [`shorebird`](tools/shorebird/) | `shorebird` | API key |
| [`claude`](tools/claude/) | `claude` | `claude auth login` (Claude subscription) |
| [`codex`](tools/codex/) | `codex` | `codex login` |

**Token integrations.** Supabase, Vercel, Netlify, Cloudflare, GitLab, Stripe, and Shorebird keep their own logins in the OS keychain or a fixed folder, which every persona would share. For these, `loki add` asks for a token with hidden input and keeps it in the persona. The launcher passes it in the CLI's token variable, which the CLI uses before its shared login. Until a token is saved, the launcher passes a placeholder the CLI rejects, so a persona never falls back to another account. To add a token from a script, pipe it on stdin, for example from your password manager's CLI. Never put tokens in command arguments.

| Command | Purpose |
| --- | --- |
| `loki tools list` | Installed integrations for this persona |
| `loki tools catalog` | Browse the full catalog |
| `loki add TOOL` | Enable an integration and sign in |
| `loki tools install TOOL` | Enable without signing in |
| `loki tools remove TOOL` | Disable; keep saved credentials |
| `loki tools show TOOL` | Inspect configuration and login details |
| `loki --profile work add gcloud` | Connect another persona without changing this folder |

Local integrations show their installed directory in a `Source` column. `list` and `catalog` accept `--all` to include shared dependencies, or `--json` for structured output.

For direct MCP servers already configured in a persona's client, use `loki add mcp codex SERVER` or `loki add mcp claude SERVER`.

## Agent and shell behavior

`loki status` returns JSON with the effective persona and its source. `loki tools list --json` reports its installed integrations.

Loki never changes your shell's environment. The only startup change is one line that puts `~/.config/lokishell/bin` first on `PATH`; there are no prompt hooks, `cd` wrappers, or direnv. Agents see ordinary commands and ordinary variables. Any process that finds `git`, `gh`, `claude`, and so on through `PATH` (agent tool shells, scripts, Git hooks, `subprocess` calls) gets the persona of the directory it runs in. Runners that skip startup files can add the line explicitly:

```sh
eval "$(loki hook bash)"                # or zsh; prints only the PATH line
```

Existing desktop app accounts and hosted connections follow their app login.

Loading an existing persona is read-only. `loki setup` prepares launchers for all existing personas; run it once in your regular terminal when upgrading from 0.7.0 or if a launcher is missing. Agents then reuse those launchers without changing permissions or creating files.

**Agent filesystem permissions:** A saved login does not grant sandbox access. Native CLIs may write credentials, caches, or logs even when checking an account. For example, `gcloud auth list` needs read/write access to `~/.config/lokishell/profiles/<persona>/gcloud/` (or the corresponding path under `LOKI_HOME`). This explains why the same command can work in your terminal and fail in an agent. Configure that directory's access in the agent runner, subject to its policy. Loki cannot grant it; resetting personas or logging in again will not fix a sandbox denial. See the [gcloud setup checklist](tools/gcloud/README.md#agent-sandbox-access).

## Clean up or reset

| Command | Effect |
| --- | --- |
| `loki clean` | Unlink this folder; fall back to the global persona. Keep shared logins. |
| `loki clean --global` | Clear this persona's managed logins. Keep settings and agent history. |
| `loki reset` | Erase all personas, managed credentials, history, custom integrations, assignments, and hooks in the current Loki store. Keep the executable. |

Reset requires two interactive confirmations. Stop running agents first. Open terminals keep the now-empty launcher directory on `PATH`, so commands simply run natively. Local cleanup does not revoke browser sessions or provider-side grants.

## How it works

Loki works like a version manager's shims. It puts a small launcher for each enabled integration's commands, such as `gh`, `git`, `firebase`, `aws`, or `shorebird`, first on `PATH`. Each time one runs, the launcher walks up from the current directory to find its persona (folder, then repository/worktree, then global), applies only that tool's persona settings to that one process, and starts the native executable. Nothing is exported to the shell, so moving between folders needs no refresh and leaves nothing behind.

Configuration paths and credential overrides apply to that command and its children. For example, Firebase receives its own `XDG_CONFIG_HOME`; an unrelated command in the same terminal keeps your existing XDG configuration. If the persona hasn't enabled a tool, its launcher runs the native command unchanged.

Git keeps your configuration. The persona's Git config includes your `~/.gitconfig` (and `~/.config/git/config`) first, then adds the persona's default name and email and a GitHub-only credential helper. Repository settings such as `git config user.email` and explicit `GIT_AUTHOR_*`/`GIT_COMMITTER_*` variables still win, as they do without Loki. GitHub SSH remotes are fetched over HTTPS so the persona's token is used.

For example, starting with a new `work` persona:

```sh
cd ~/work/acme-api
loki use work
loki add gcloud
gcloud config set project acme-dev
```

Loki's store defaults to `~/.config/lokishell/`; `LOKI_HOME` can override it. After this example, its main files are:

```text
~/.config/lokishell/
  settings.json                 # global persona, folder/worktree assignments, shell setup
  bin/gcloud                    # launcher; the installed Google CLI stays in place
  profiles/work/
    profile.json                # enabled integrations and their settings
    gcloud/                     # Google CLI credentials, configuration, and logs
      configurations/config_default
```

Nothing is written into `~/work/acme-api/`.

| Command | What changes |
| --- | --- |
| `loki use work` | Creates the persona and records the folder assignment in `settings.json`. Project files are not touched. |
| `loki add gcloud` | Enables the integration in `profile.json`, creates its launcher, and runs Google's login with `CLOUDSDK_CONFIG` pointing to `profiles/work/gcloud/`. Login saves credentials and account settings there. |
| `gcloud config set project acme-dev` | Writes the project setting into that persona's active gcloud configuration. Other folders using `work` share it. |
| `cd ~/projects/side-project` | Nothing happens. The next `gcloud` there resolves that folder's persona; credentials are never copied between folders. |

`loki use` also installs the marked `PATH` line in `.zshenv`/`.zshrc` or `.bashrc`/`.bash_profile`; `--no-shell` skips this. It's in both files because Homebrew and macOS `path_helper` reorder `PATH` between them. Existing settings and permissions remain. Other integrations use paths such as `codex/` and `claude/` inside the persona. Removing an integration restores native command behavior; reset removes the launchers and only Loki's marked blocks.

Use commands through `PATH`. Absolute executable paths, aliases or functions that bypass the launchers, project-local CLIs run through `npx` or npm scripts, and independently launched desktop apps use their own configuration. Child processes inherit the settings of the CLI that launched them. Python and Node SDK scripts are not launched through Loki, so they keep your shell's `GOOGLE_APPLICATION_CREDENTIALS`; the **`adc`** integration provides the persona's ADC login for Google commands. Set `LOKI_PROFILE=NAME` on a command to pin a persona explicitly.

Personas share your OS user's permissions. Credentials use native stores or private local files; LokiShell does not encrypt those files. See each [integration's documentation](tools/) for supported login modes and cleanup limits.

## Add an integration

```sh
loki tools install --from ./my-tool
```

A tool directory contains `tool.toml` and, when needed, `adapter.py`. See [CONTRIBUTING.md](CONTRIBUTING.md) for the schema and tests.
