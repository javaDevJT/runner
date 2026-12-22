# Rattle runner for GitHub Actions

This fork builds a self-hosted GitHub Actions runner for **Linux x64**. The listener and worker are written in Rattle. One native executable handles registration, job dispatch and step execution. The archive includes Node.js 24 and the `config.sh`, `run.sh` and `svc.sh` entry points.

[![Runner CI](https://github.com/javaDevJT/runner/actions/workflows/build.yml/badge.svg)](https://github.com/javaDevJT/runner/actions/workflows/build.yml)

## Try it

Build on an x86-64 Linux host with Bazelisk and the [build prerequisites](docs/runner-rattle.md#build-and-check).

```sh
./src/dev.sh prove Release
./src/dev.sh test Release
./src/dev.sh package Release
./scripts/check-runner-baseline.sh
```

The last command compares the packaged runner with the checksum-pinned official Linux release using temporary repositories, isolated credentials and local job services. It downloads the reference archive and the pinned checkout and setup-node actions. No GitHub runner registration is required.

**Before replacing a runner**, read the [compatibility matrix](docs/runner-compatibility.md) and [migration and rollback procedure](docs/runner-rattle.md#move-an-existing-runner). Start with a disposable machine and trusted jobs. This is an independent fork. It has a separate release channel and a bounded set of compatibility tests.

## Guides

- [Installation, proofs and service operation](docs/runner-rattle.md) · [Host requirements](docs/start/envlinux.md) · [Connectivity checks](docs/checks/network.md)
- [Supported workflows and remaining risks](docs/runner-compatibility.md) · [Measurements against the original](docs/runner-rattle-benchmarks.md)
- [Development and CI](docs/contribute.md) · [Dependency updates and releases](docs/dependency-management.md) · [Scripts](scripts/README.md)
- [Systemd automation](docs/automate.md) · [Upstream design records](docs/adrs) · [License](LICENSE)
