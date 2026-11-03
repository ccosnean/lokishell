# gcloud

Runs gcloud auth login using persona-scoped Google storage. Install the upstream Google Cloud CLI separately.

`loki who` uses [`gcloud auth list --filter=status:ACTIVE --format=value(account)`](https://docs.cloud.google.com/sdk/gcloud/reference/auth/list) to report the active credentialed account. ADC is a separate login and has its own row when installed.

## Agent sandbox access

Loki selects the account's storage directory; the agent runner decides whether a command can access it. Your terminal can use a saved login while an agent running as the same OS user is blocked by its filesystem sandbox.

Even `gcloud auth list` opens local credential databases for writing and sets their file permissions. Other gcloud operations may refresh tokens or write logs. These are gcloud's own filesystem operations; loading an existing Loki persona is read-only. `loki who` invokes gcloud and has the same access requirements.

Before using gcloud from an agent:

1. Run `loki status` in the agent's shell to check the selected persona and its `storage` path. This does not invoke gcloud.
2. Configure the runner to permit reads, writes, and file permission changes within that storage path's `gcloud/` directory, if its policy allows. For `personal` with the default Loki store, this is `~/.config/lokishell/profiles/personal/gcloud/`. Resolve `~` to your home directory when the runner requires an absolute path. Other tools have their own storage requirements.
3. Retry `gcloud auth list` in the agent session after the runner applies the permission change. If policy forbids this access, run the command in an authorized terminal or session.

An `Operation not permitted` error for this directory can be a sandbox denial even when the login works in your terminal. `loki setup` prepares Loki's launchers and shell hooks; it does not grant sandbox access. Logging in again or running `loki reset` does not resolve that denial. Loki keeps the selected persona's credentials rather than falling back to another account.

Environment names, storage paths, and lifecycle rules are defined in [tool.toml](tool.toml). See the repository [contribution guide](../../CONTRIBUTING.md) for extension and testing instructions.
