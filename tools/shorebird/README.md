# shorebird

Gives each persona its own Shorebird API key. `loki add shorebird` asks for a key that starts with `sb_api_` (hidden input, or one line piped on stdin) and saves it in a private persona file. The `shorebird` launcher passes it as `SHOREBIRD_TOKEN`, which Shorebird uses ahead of any saved `shorebird login`. Flutter and other processes that Shorebird starts inherit it.

Create a personal API key or a service account key in the [Shorebird console](https://console.shorebird.dev). Tokens from the removed `shorebird login:ci` command stopped working on 2026-10-01, and Shorebird rejects them.

Why a key instead of `shorebird login`: on macOS the CLI saves its login under `~/Library/Application Support/shorebird/`, a location only `HOME` can change. Loki doesn't override `HOME`, so a browser login would be shared by every persona. While Shorebird is enabled without a saved key, the launcher sets a placeholder that Shorebird rejects. The persona never falls back to that shared login. For the same reason, `shorebird login` and `shorebird logout` don't apply inside the persona; use `loki add shorebird` and `loki clean --global`.

`loki who` runs `shorebird account --json` and shows the account email Shorebird reports for the key. `loki clean --global` deletes the persona's saved key. It does not revoke the key; revoke it in the console.

Environment names, storage paths, and lifecycle rules are defined in [tool.toml](tool.toml). See the repository [contribution guide](../../CONTRIBUTING.md) for extension and testing instructions.
