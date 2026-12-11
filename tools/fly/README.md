# fly

Gives each persona its own flyctl configuration directory through `FLY_CONFIG_DIR`. `loki add fly` runs `fly auth login`, and the token it saves stays in the persona's `config.yml`. Both `fly` and `flyctl` are launched with the persona's directory. Inherited `FLY_ACCESS_TOKEN` and `FLY_API_TOKEN` are cleared for them, because flyctl would use those instead of the persona login.

The directory also holds flyctl's state and its background agent's socket and logs. Each persona therefore runs its own agent and WireGuard peers.

`loki who` runs `fly auth whoami` and shows the account email. When `config.yml` has no saved token, it reports not signed in without starting flyctl. `loki clean --global` deletes the persona's `config.yml`, which signs out locally. To also revoke the token, run `fly auth logout` in the persona first. A running agent keeps its token until it stops; run `fly agent stop` if needed.

Environment names, storage paths, and lifecycle rules are defined in [tool.toml](tool.toml). See the repository [contribution guide](../../CONTRIBUTING.md) for extension and testing instructions.
