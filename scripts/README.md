# Runner scripts

Run commands from the repository root on Linux x64.

## Verification

- [check-workflows.sh](check-workflows.sh) verifies the actionlint download and lints all workflow definitions.
- [check-runner-baseline.sh](check-runner-baseline.sh) compares the newly built archive with the checksum-pinned release. [check-runner-parity.py](check-runner-parity.py) checks workflow behavior. [check-runner-checkout.py](check-runner-checkout.py) runs the official checkout action against an isolated local Git repository. [check-runner-setup-node.py](check-runner-setup-node.py) verifies the unmodified setup-node action with a seeded tool cache.
- [benchmark-runner-startup.py](benchmark-runner-startup.py) measures package size, CLI time and resident memory. [benchmark-runner-job.py](benchmark-runner-job.py) measures one-shot jobs. Both job harnesses use [runner_fixture.py](runner_fixture.py). See the [benchmark methodology](../docs/runner-rattle-benchmarks.md).
- [update_runner_node.py](update_runner_node.py) checks the Linux and Alpine releases together. See [dependency maintenance](../docs/dependency-management.md).

## Containers

With a local Docker daemon, build and check the same archive used by the compatibility suite. The commands below assume a fresh development layout.

```sh
./src/dev.sh layout Release
./src/dev.sh package Release
NODE="$PWD/_layout/externals/node24/bin/node" python3 scripts/check-runner-containers.py --rattle "$PWD/_layout/bin/Runner.Listener"
./scripts/check-runner-image.sh "_package/actions-runner-linux-x64-$(cat src/runnerversion).tar.gz" runner-rattle:ci
```

The image test leaves the named tag on the host for scanning.

## Service management

[create-latest-svc.sh](create-latest-svc.sh) requires an explicit archive and SHA-256. It checks the `rattle-linux-x64` marker before executing packaged scripts. Set `ACTIONS_RUNNER_INPUT_PAT` through the environment for configure and [remove-svc.sh](remove-svc.sh). See [systemd automation](../docs/automate.md) for the commands.

[delete.sh](delete.sh) deletes an offline registration by scope and runner name and uses its separate `RUNNER_CFG_PAT` input.
