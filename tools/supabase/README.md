# supabase

Gives each persona its own Supabase personal access token. `loki add supabase` asks for a token that starts with `sbp_` (hidden input, or one line piped on stdin) and saves it in a private persona file. The `supabase` launcher passes it as `SUPABASE_ACCESS_TOKEN`. The CLI reads that before its saved login.

Create a token under [Account → Access Tokens](https://supabase.com/dashboard/account/tokens).

Why a token instead of `supabase login`: the CLI saves its login in the OS keyring, which every persona shares. While Supabase is enabled without a saved token, the launcher sets a placeholder that the CLI rejects as an invalid format. The persona never falls back to the shared keyring login. Running `supabase login` inside a persona still updates that shared keyring entry, but persona commands keep using the persona token.

The token covers Management API commands such as `supabase projects list`, `link`, `db push`, and `functions deploy`. Local development (`supabase start`) doesn't need it. Project links stay in each project's `supabase/` folder, as usual.

`loki who` runs `supabase whoami` and shows the reported email. Supabase CLI 2.x has no `whoami`; with it, `who` reports that a token is saved without naming the account. `loki clean --global` deletes the saved token. It does not revoke the token; revoke it in the dashboard.

Environment names, storage paths, and lifecycle rules are defined in [tool.toml](tool.toml). See the repository [contribution guide](../../CONTRIBUTING.md) for extension and testing instructions.
