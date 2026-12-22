# Rattle runner for GitHub Actions

This fork builds a self-hosted GitHub Actions runner for **Linux x64**. Rattle compiles one native program, installed as both `Runner.Listener` and `Runner.Worker` so supervisors can distinguish the two processes. The archive includes Node.js 24 and the `config.sh`, `run.sh` and `svc.sh` entry points.

[![Runner CI](https://github.com/javaDevJT/runner/actions/workflows/build.yml/badge.svg)](https://github.com/javaDevJT/runner/actions/workflows/build.yml)

## Try it

Build on an x86-64 Linux host with Bazelisk and the [build prerequisites](docs/runner-rattle.md#build-and-check).

```sh
./src/dev.sh prove Release
./src/dev.sh test Release
./src/dev.sh package Release
./scripts/check-runner-baseline.sh
```

The last command compares both packages in isolated workspaces. It downloads the official Linux release and pinned archives for checkout, setup-node, cache, upload-artifact, download-artifact and actions-commons. It checks their SHA-256 digests before use. Jobs use local services and synthetic credentials, so no runner registration is required.

**Before replacing a runner**, read the [compatibility matrix](docs/runner-compatibility.md) and [migration and rollback procedure](docs/runner-rattle.md#move-an-existing-runner). Start with a disposable machine and trusted jobs. This is an independent fork. It has a separate release channel and a bounded set of compatibility tests.

## Guides

- [Installation, proofs and service operation](docs/runner-rattle.md) · [Host requirements](docs/start/envlinux.md) · [Connectivity checks](docs/checks/network.md)
- [Proof coverage and trust boundary](docs/runner-rattle.md#what-the-proof-covers) · [Add a verified decision](docs/contribute.md#add-a-verified-decision)
- [Supported workflows and remaining risks](docs/runner-compatibility.md) · [Expected test outcomes](scripts/runner-baseline.txt)
- [Measurements against the original](docs/runner-rattle-benchmarks.md) · [Baseline samples](docs/res/runner-rattle-samples.csv) · [Checkout and reporting timings](docs/runner-rattle-benchmarks.md#checkout-and-reporting-rehearsal) · [Rebuild the baseline CSV](docs/runner-rattle-benchmarks.md#how-to-reproduce)
- [Maintaining the Rattle port](docs/contribute.md#maintaining-the-rattle-port) · [Development and CI](docs/contribute.md) · [Dependency updates and releases](docs/dependency-management.md) · [Scripts](scripts/README.md)
- [Systemd automation](docs/automate.md) · [Upstream design records](docs/adrs) · [License](LICENSE)
