# cloudflare

Gives each persona its own Cloudflare API token for Wrangler. `loki add cloudflare` asks for the token (hidden input, or one line piped on stdin) and saves it in a private persona file. The `wrangler` launcher passes it as `CLOUDFLARE_API_TOKEN`. It also clears inherited `CLOUDFLARE_API_KEY`/`CLOUDFLARE_EMAIL` and the legacy `CF_*` credentials, which Wrangler would otherwise use first.

Create a token on the [API Tokens](https://dash.cloudflare.com/profile/api-tokens) page; the **Edit Cloudflare Workers** template covers `wrangler deploy`. If the token can access several accounts, set `account_id` in `wrangler.toml` or `CLOUDFLARE_ACCOUNT_ID` as usual.

Why a token instead of `wrangler login`: Wrangler keeps its OAuth login in `~/.wrangler` when that folder exists, otherwise in the XDG config folder or an optional keyring. All of those are shared by every persona. An API token takes priority over that login. While the integration is enabled without a saved token, the launcher sets a placeholder that Cloudflare rejects. The persona never falls back to the shared login.

Wrangler installed as a project dependency and run through `npx wrangler` or an npm script doesn't pass through the launcher. To use the persona token there, run the globally installed `wrangler`.

`loki who` runs `wrangler whoami --json` and shows the email Cloudflare reports for the token, or the token type for account-owned tokens. `loki clean --global` deletes the saved token. It does not revoke the token; revoke it in the dashboard.

Environment names, storage paths, and lifecycle rules are defined in [tool.toml](tool.toml). See the repository [contribution guide](../../CONTRIBUTING.md) for extension and testing instructions.
