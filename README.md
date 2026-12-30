# Rattle runner for GitHub Actions

This fork builds a self-hosted GitHub Actions runner for **Linux x64**. Rattle compiles one native program, installed as both `Runner.Listener` and `Runner.Worker` so supervisors can distinguish the two processes. The archive includes Node.js 24 and the `config.sh`, `run.sh` and `svc.sh` entry points.

[![Runner CI](https://github.com/javaDevJT/runner/actions/workflows/build.yml/badge.svg)](https://github.com/javaDevJT/runner/actions/workflows/build.yml)

## Try it

Build on an x86-64 Linux host with Bazelisk and the [build prerequisites](docs/runner-rattle.md#build-and-check).

```sh
./src/dev.sh prove Release
./src/dev.sh test Release
./src/dev.sh package Release
./scripts/check-runner-workflows.sh
```

The proof gate checks the production code and rejects deliberately broken rules. [Source checks](src/Runner.Rattle/tests/proof_sources.py) tie those rules to the pinned C# implementation or document the Linux-specific policy. The last command runs the packaged Rattle listener with synthetic credentials and local services. It downloads checksum-pinned actions for checkout, setup-node, cache, artifact transfer and actions-commons. No runner registration is required.

**Before replacing a runner**, read the [compatibility matrix](docs/runner-compatibility.md) and [migration and rollback procedure](docs/runner-rattle.md#move-an-existing-runner). Start with a disposable machine and trusted jobs. This is an independent fork. It has a separate release channel and a bounded set of compatibility tests.

## Guides

- [Installation, proofs and service operation](docs/runner-rattle.md) · [Host requirements](docs/start/envlinux.md) · [Connectivity checks](docs/checks/network.md)
- [Proof coverage and trust boundary](docs/runner-rattle.md#what-the-proof-covers) · [PR proof selection](docs/contribute.md#pull-request-proof-selection) · [Production call inventory](src/Runner.Rattle/tests/proof_inventory.py) · [Add a verified decision](docs/contribute.md#add-a-verified-decision)
- [GitHub protocol contracts](docs/runner-github-protocol.md) · [Links to production decisions](src/Runner.Rattle/github_protocol/production.tsv) · [Reproduce the source and proof checks](docs/runner-github-protocol.md#reproduce-the-checks)
- [Supported workflows and remaining risks](docs/runner-compatibility.md) · [Job container paths](docs/runner-rattle.md#job-container-paths) · [Workflow report checks](scripts/runner_baseline.py)
- [Private workflow checks](docs/runner-compatibility.md#offline-checks-against-private-workflows) · [Checks with project source](docs/runner-compatibility.md#checks-with-project-source) · [Workload checks still open](docs/runner-compatibility.md#workload-checks-still-open)
- [Qualify a controller worker](scripts/README.md#qualify-a-controller-worker) · [Remote BuildKit check](scripts/README.md#remote-buildkit-check) · [Live GitHub job](docs/runner-compatibility.md#live-github-job) · [Pilot and rollback](docs/runner-compatibility.md#pilot-and-rollback)
- [Measurements against the original](docs/runner-rattle-benchmarks.md) · [Baseline samples](docs/res/runner-rattle-samples.csv) · [Checkout and reporting timings](docs/runner-rattle-benchmarks.md#checkout-and-reporting-rehearsal) · [Rebuild the baseline CSV](docs/runner-rattle-benchmarks.md#how-to-reproduce)
- [Linux runner speed comparison](docs/runner-rattle-benchmarks.md#linux-runner-speed-comparison) · [Runtime samples](docs/res/runner-rattle-speed.csv) · [Reproduce the runtime comparison](docs/runner-rattle-benchmarks.md#reproduce-the-runtime-comparison)
- [Maintaining the Rattle port](docs/contribute.md#maintaining-the-rattle-port) · [Development and CI](docs/contribute.md) · [Dependency updates and releases](docs/dependency-management.md) · [Scripts](scripts/README.md)
- [Systemd automation](docs/automate.md) · [Upstream design records](docs/adrs) · [License](LICENSE)
