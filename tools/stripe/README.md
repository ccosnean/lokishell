# stripe

Gives each persona its own Stripe API key for the Stripe CLI. `loki add stripe` asks for a secret (`sk_`) or restricted (`rk_`) key (hidden input, or one line piped on stdin) and saves it in a private persona file. The `stripe` launcher passes it as `STRIPE_API_KEY`, which takes precedence over every other key the CLI knows. That includes the keys `stripe login` saves.

Prefer a test-mode or restricted key from [API keys](https://dashboard.stripe.com/apikeys). Loki stores the key in a plain private file (mode 0600), like other persona credentials; it doesn't encrypt it.

Why a key instead of `stripe login`: the CLI saves login keys in the OS keychain, shared by every persona. While Stripe is enabled without a saved key, the launcher sets a placeholder that Stripe rejects. The persona never falls back to the shared login. Commands such as `stripe listen` and `stripe trigger` work with the key.

`loki who` reports the saved key's kind, such as *Restricted test-mode key*, from its public prefix. It sends no request, so it doesn't confirm that the key still works, and Stripe keys don't name an account email. `loki clean --global` deletes the saved key. It does not roll or revoke it; do that in the dashboard.

Environment names, storage paths, and lifecycle rules are defined in [tool.toml](tool.toml). See the repository [contribution guide](../../CONTRIBUTING.md) for extension and testing instructions.
