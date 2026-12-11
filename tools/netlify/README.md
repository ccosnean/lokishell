# netlify

Gives each persona its own Netlify personal access token. `loki add netlify` asks for the token (hidden input, or one line piped on stdin) and saves it in a private persona file. The `netlify` and `ntl` launchers pass it as `NETLIFY_AUTH_TOKEN`. The CLI uses that before its saved login.

Create a token under [User settings → Applications → Personal access tokens](https://app.netlify.com/user/applications#personal-access-tokens).

Why a token instead of `netlify login`: the CLI saves its login in the OS keychain or one global config file, shared by every persona. While Netlify is enabled without a saved token, the launcher sets a placeholder that Netlify rejects. The persona never falls back to the shared login.

The Netlify CLI installed as a project dependency and run through `npx netlify` or an npm script doesn't pass through the launcher.

`loki who` runs `netlify api getCurrentUser` and shows the user's email. `loki clean --global` deletes the saved token. It does not revoke the token; revoke it in Netlify.

Environment names, storage paths, and lifecycle rules are defined in [tool.toml](tool.toml). See the repository [contribution guide](../../CONTRIBUTING.md) for extension and testing instructions.
