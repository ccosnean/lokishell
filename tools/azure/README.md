# azure

Gives each persona its own Azure CLI configuration directory through `AZURE_CONFIG_DIR`. `loki add azure` runs `az login`. Accounts, subscriptions (`azureProfile.json`), the MSAL token cache, and service principal entries all stay inside the persona.

The persona directory also holds the CLI's `config` file and, unless you've set `AZURE_EXTENSION_DIR`, its extensions. Each persona therefore keeps its own `az config` settings and installs its own extensions.

On macOS and Linux the token cache is a private file in that directory. Leave `core.encrypt_token_cache` off: when it's on, macOS moves the cache into a single Keychain entry that every persona would share. The launcher clears an inherited `AZURE_CORE_ENCRYPT_TOKEN_CACHE` so it can't turn this on from your shell.

`loki who` reads the user of the persona's default subscription from `azureProfile.json`, without starting `az`. It reports saved credentials, not a verified live session. `loki clean --global` deletes the persona's account list and token caches, a local sign-out like `az account clear`. It does not revoke refresh tokens on the server.

Environment names, storage paths, and lifecycle rules are defined in [tool.toml](tool.toml). See the repository [contribution guide](../../CONTRIBUTING.md) for extension and testing instructions.
