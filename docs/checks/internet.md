# GitHub API connectivity

Run the connectivity check on the runner host as the account that will run the listener.

```sh
./config.sh --check --url https://github.com/OWNER/REPO
```

Use the target GitHub Enterprise Server URL for an enterprise installation. The check contacts the GitHub rate-limit endpoint when no personal access token is supplied. See [network troubleshooting](network.md) for failures.
