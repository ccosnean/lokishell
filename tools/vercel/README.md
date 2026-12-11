# vercel

Gives each persona its own Vercel access token. `loki add vercel` asks for the token (hidden input, or one line piped on stdin) and saves it in a private persona file. The `vercel` and `vc` launchers pass it as `VERCEL_TOKEN`. When that variable is set, the CLI ignores its saved `vercel login` (in `auth.json` or the keyring) and never writes the token to disk.

Create a token in Vercel under **Account Settings → Tokens**, scoped to the teams the persona needs. With a token, the CLI doesn't use the team you last selected with `vercel switch`. Linked projects carry their own team, and `--scope` selects one explicitly.

Why a token instead of `vercel login`: the saved login lives in one global folder or the OS keyring, shared by every persona. While Vercel is enabled without a saved token, the launcher sets a placeholder that Vercel rejects. The persona never falls back to the shared login.

The Vercel CLI installed as a project dependency and run through `npx vercel` or an npm script doesn't pass through the launcher.

`loki who` runs `vercel whoami`, which prints the token owner's username. `loki clean --global` deletes the saved token. It does not revoke the token; delete it in Vercel.

Environment names, storage paths, and lifecycle rules are defined in [tool.toml](tool.toml). See the repository [contribution guide](../../CONTRIBUTING.md) for extension and testing instructions.
