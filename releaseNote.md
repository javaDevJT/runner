## What's Changed

The Linux x64 runner is implemented in Rattle. The package includes Node.js 24 and supports service installation with systemd.

## Linux x64

```bash
version=<RUNNER_VERSION>
asset="actions-runner-linux-x64-$version.tar.gz"
mkdir actions-runner && cd actions-runner
curl --fail --location --remote-name "<RELEASE_REPOSITORY>/releases/download/v$version/$asset"
printf '%s  %s\n' '<LINUX_X64_SHA>' "$asset" | sha256sum --check
tar -xzf "$asset"
```

Get a registration token from the target repository, organization, or enterprise. Supply it with `--token` or `ACTIONS_RUNNER_INPUT_TOKEN` and use `./config.sh --unattended --disableupdate --url YOUR_GITHUB_URL` to register. Start the listener with `./run.sh`. See the [Rattle runner guide](<RELEASE_REPOSITORY>/blob/v<RUNNER_VERSION>/docs/runner-rattle.md) for systemd installation and compatibility details.

## SHA-256 Checksums

- actions-runner-linux-x64-<RUNNER_VERSION>.tar.gz <!-- BEGIN SHA linux-x64 --><LINUX_X64_SHA><!-- END SHA linux-x64 -->
