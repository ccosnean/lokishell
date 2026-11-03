# adc

Runs gcloud auth application-default login, temporarily clearing GOOGLE_APPLICATION_CREDENTIALS for the login command, and saves the result in the persona. Like every integration, its GOOGLE_APPLICATION_CREDENTIALS applies only to launched Google commands. Loki doesn't export it to the shell, so Python, Node, and other SDK scripts keep your own credentials. To point a script at the persona's ADC file, set GOOGLE_APPLICATION_CREDENTIALS to `~/.config/lokishell/profiles/<persona>/gcloud/application_default_credentials.json` for that command.

`loki who` reads only identity fields from the persona's ADC file. It reports saved credentials, not a verified live session. Service-account credentials usually contain an email; user ADC may not. It never substitutes the gcloud CLI account or prints an access token.

Environment names, storage paths, and lifecycle rules are defined in [tool.toml](tool.toml). See the repository [contribution guide](../../CONTRIBUTING.md) for extension and testing instructions.
