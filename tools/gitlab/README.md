# gitlab

Gives each persona its own GitLab personal access token for `glab`. `loki add gitlab` asks for the token (hidden input, or one line piped on stdin) and saves it in a private persona file. The `glab` launcher passes it as `GITLAB_TOKEN`, which glab uses before its saved login.

The launcher also sets `GITLAB_HOST`, the only host glab sends the token to. It defaults to `gitlab.com`. For GitLab Self-Managed or Dedicated, set the persona's host before adding the token:

```sh
loki tools configure gitlab --set host=gitlab.example.com
loki add gitlab
```

With a host set, glab in that persona targets that host even inside a repository cloned from another one. Inherited `GITLAB_ACCESS_TOKEN`, `OAUTH_TOKEN`, `GITLAB_URI`, `GL_HOST`, and `GITLAB_API_HOST` are cleared for glab, so they can't redirect the persona token to another host.

Why a token instead of `glab auth login`: glab saves logins in the OS keyring by default, shared by every persona. While GitLab is enabled without a saved token, the launcher sets a placeholder that GitLab rejects. The persona never falls back to the shared login.

This integration covers `glab` only. Git pushes and pulls over HTTPS still use your own Git credential helpers or SSH keys.

`loki who` runs `glab api user --jq .username` and shows the token owner's username. `loki clean --global` deletes the saved token. It does not revoke the token; revoke it in GitLab.

Environment names, storage paths, and lifecycle rules are defined in [tool.toml](tool.toml). See the repository [contribution guide](../../CONTRIBUTING.md) for extension and testing instructions.
