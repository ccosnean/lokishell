# aws

Gives each persona its own AWS CLI config and credentials files. The `aws` launcher sets `AWS_CONFIG_FILE`, `AWS_SHARED_CREDENTIALS_FILE`, and `AWS_LOGIN_CACHE_DIRECTORY` to paths inside the persona. Every native setup command run in a persona folder (`aws login`, `aws configure`, `aws configure sso`) writes there.

```sh
loki add aws                            # aws login: browser sign-in with console credentials (CLI 2.32+)
loki add aws --set method=sso           # aws configure sso: IAM Identity Center
loki add aws --set method=keys          # aws configure: access keys
```

Named profiles work as usual inside the persona's files, and `AWS_PROFILE` or `--profile` selects one of them. Inherited `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN`, and web-identity or container credential variables are cleared for `aws`, because they would override the persona's profiles.

Limits:

- **IAM Identity Center tokens** are cached in `~/.aws/sso/cache/`, and assumed-role credentials in `~/.aws/cli/cache/`. The AWS CLI offers no setting to move either. Cache files are named after the `sso-session` name, or the start URL for legacy profiles. **Give each persona's `sso-session` a distinct name** so personas don't share a cached token. `loki clean --global` doesn't clear these shared caches.
- SDKs, Terraform, CDK, and other programs started outside `aws` keep your shell's AWS configuration. Point them at the persona files explicitly if needed.

`loki who` runs `aws sts get-caller-identity` and shows the caller ARN. It reports a missing login as not signed in, and an expired session separately. `loki clean --global` deletes the persona's `credentials` file and `aws login` cache. It keeps `config`, which holds profile settings rather than secrets.

Environment names, storage paths, and lifecycle rules are defined in [tool.toml](tool.toml). See the repository [contribution guide](../../CONTRIBUTING.md) for extension and testing instructions.
