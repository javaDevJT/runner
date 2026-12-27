# GitHub Actions API check

From the extracted package, check access to the runner-management API using a personal access token for the target scope.

```sh
./config.sh --check --url https://github.com/OWNER/REPO
```

Set `ACTIONS_RUNNER_INPUT_PAT` in the launch environment to include the runner-management check. Use the organization or enterprise URL for a runner at that scope. An HTTP 401 or 403 indicates that the API responded and declined the credentials or access. See [runner registration](../runner-rattle.md#run-the-native-package) and [network troubleshooting](network.md).
