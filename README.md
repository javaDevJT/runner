![Rattle, a racing rattlesnake in an orange helmet speeding across the desert](docs/res/rattle.webp)

# Rattle runner for GitHub Actions

[![Runner CI](https://github.com/javaDevJT/runner/actions/workflows/build.yml/badge.svg?branch=main)](https://github.com/javaDevJT/runner/actions/workflows/build.yml) · [Try it](#try-it) · [Benchmarks](#100-jobs-two-runners-one-linux-host) · [Compatibility](docs/runner-compatibility.md) · [Discussions](https://github.com/javaDevJT/runner/discussions) · [MIT license](LICENSE)

**One Bash step, from a fresh listener to a clean exit in 0.52 seconds.** The original [actions/runner](https://github.com/actions/runner) took 2.76 seconds on the same local job. That’s **5.26× as long** at the median.

Rattle is an independent **Linux x64** fork for people who run GitHub Actions on their own machines. It replaces the C# listener and worker with a native program written in [Rattle](https://github.com/anthropics/rattle). You get the familiar `config.sh`, `run.sh` and `svc.sh` entry points, Node.js 24 for JavaScript actions, and a way to run shell steps locally without registering a runner.

## 100 jobs, two runners, one Linux host

For each workload we launched ten fresh listeners per build in shuffled order. The clock started at process launch and stopped at exit, including job acquisition, execution and cleanup. Each Bash step wrote a file, read it back and checked the result.

![Median seconds for actions/runner versus Rattle. One Bash step 2.76 vs 0.52, sixteen 3.17 vs 1.26, one with reporting 2.85 vs 0.80, sixteen with reporting 4.15 vs 3.56, checkout and cleanup 6.16 vs 3.53.](docs/res/runner-job-times.svg)

The biggest gain was on the shortest job. With `actions/checkout`, a verification step and the post-action cleanup, **Rattle saved 2.63 seconds** at the median. The compressed Linux package also shrank **33.7%**, from 142.7 MB to 94.6 MB. Both packages include Node.

<details>
<summary><strong>Where did the original runner win?</strong> See all 20 runs with 16 steps and reporting.</summary>

![Each dot is one 16-step job with live and archived logs. Four upstream runs finished in 3.23–3.30 seconds and six in 4.14–4.33 seconds. All ten Rattle runs finished in 3.50–3.95 seconds.](docs/res/runner-reporting-runs.svg)

Four upstream jobs beat the fastest Rattle job. The other six finished behind the slowest. Reporting adds live logs and uploads, and Rattle made more HTTP requests in this workload. Network latency can change the result.

</details>

We built [actions/runner at `55f52e5`](https://github.com/actions/runner/commit/55f52e57985ab40b2bce0e5747564787525abaae) and [Rattle at `95f37e8`](https://github.com/javaDevJT/runner/commit/95f37e8ee70b91b83ab13e67ca5b73d4c9a2a383) from source in Release mode. Both reported **2.339.0**. These December 2026 measurements used local services and a local Git remote. They exclude GitHub queue time and internet transfers. Ratios use unrounded medians.

[Reproduce the comparison](docs/runner-rattle-benchmarks.md#how-to-reproduce) · [Download the CSV](docs/res/runner-rattle-samples.csv) · [See the six paired checkout and reporting jobs](docs/runner-rattle-benchmarks.md#checkout-and-reporting-rehearsal)

## Try it

On a disposable x86-64 Linux host, install [Bazelisk and the build dependencies](docs/runner-rattle.md#build-and-check). The default compiler needs AVX2. Use a full clone so the proof tools can read the original C# revision.

```sh
git clone https://github.com/javaDevJT/runner.git
cd runner
./src/dev.sh layout Release
./_layout/run.sh --version
```

**Pass a value between two local steps.** This uses the packaged shell runner and the same environment and output files you use in a workflow. It needs no token, registration or GitHub job.

```sh
demo=$(mktemp -d)
mkdir "$demo/work"
echo 'echo "GREETING=hello" >> "$GITHUB_ENV"' > "$demo/work/setup.sh"
echo 'echo "message=$GREETING from Rattle" >> "$GITHUB_OUTPUT"' > "$demo/work/greet.sh"
./_layout/run.sh --workspace "$demo/work" --outputs "$demo/out" -- setup.sh greet.sh
cat "$demo/out/2.output"
# message=hello from Rattle
```

For a real pilot, start with trusted jobs on an isolated machine. Check the [host requirements](docs/start/envlinux.md), [configure the package](docs/runner-rattle.md#run-the-native-package) and keep a [rollback path](docs/runner-compatibility.md#pilot-and-rollback). This fork has its own release channel. Keep using the [official runner](https://github.com/actions/runner) for platforms outside Linux x64.

## What can I run?

| Workload | What to check first |
| --- | --- |
| Bash, JavaScript and composite actions | [Workflow fixtures](docs/runner-compatibility.md#verify-the-candidate) exercise checkout, setup-node, cache, artifact transfer and post steps. |
| Docker actions and service containers | Check [volume paths](docs/runner-rattle.md#job-container-paths), [service startup](docs/runner-rattle.md#docker-service-startup) and [container hooks](docs/runner-rattle.md#container-hooks) on your host. |
| Ephemeral or persistent runners | Review [one-shot startup and service operation](docs/runner-rattle.md#run-the-native-package), [migration](docs/runner-rattle.md#move-an-existing-runner) and the [live GitHub job](docs/runner-compatibility.md#live-github-job). |
| Private workflows and browser suites | [Replay your workload](docs/runner-compatibility.md#offline-checks-against-private-workflows) and check the [open qualification gaps](docs/runner-compatibility.md#workload-checks-still-open) before switching. |

## What happens if you break a rule?

Would you let a runner kill an unrelated process just because its PID is 42? The [cleanup policy](src/Runner.Rattle/policy/src/lib.rt) requires a tracking marker. A [deliberately broken version](src/Runner.Rattle/policy/mutations.json) makes an exception for PID 42. CI checks that the proof rejects that exact mistake. An unrelated compiler error fails the test too.

The [protocol suite](docs/runner-github-protocol.md) has **710 proof libraries** and **7,928 deliberate regressions**. Its [source map](src/Runner.Rattle/github_protocol/production.tsv) links the models to **345 production decisions**. The proofs check the stated rules. Tests and live pilots still have to cover network services, the kernel and the behavior of real workloads.

<details>
<summary><strong>Run the full checks</strong> with the pinned reference and packaged workflow fixtures</summary>

```sh
./src/dev.sh prove Release
./src/dev.sh test Release
./src/dev.sh package Release
(cd _package && sha256sum --check SHA256SUMS)
./scripts/check-runner-workflows.sh > workflows.jsonl
```

The last command downloads checksum-pinned action archives and runs them against local services with synthetic credentials. See [the proof boundary](docs/runner-rattle.md#what-the-proof-covers) and [how to reproduce the checks](docs/runner-github-protocol.md#reproduce-the-checks).

</details>

## Bring a workload

- [Report a difference](https://github.com/javaDevJT/runner/issues/new/choose) with the smallest workflow that reproduces it and what the official runner did. Remove credentials and private logs.
- [Ask a question](https://github.com/javaDevJT/runner/discussions/categories/q-a), [propose an idea](https://github.com/javaDevJT/runner/discussions/categories/ideas) or [share a benchmark](https://github.com/javaDevJT/runner/discussions/categories/show-and-tell). Include both commits, the host and the individual timings.
- [Send a pull request](CONTRIBUTING.md) to **`javaDevJT/runner:main`**. The owner starts checks for outside contributions after review.

## Guides

| I want to… | Start here |
| --- | --- |
| Run a service | [Installation](docs/runner-rattle.md) · [Connectivity](docs/checks/network.md) · [systemd](docs/automate.md) |
| Qualify my infrastructure | [Project source](docs/runner-compatibility.md#checks-with-project-source) · [Controller workers](scripts/README.md#qualify-a-controller-worker) · [Remote BuildKit](scripts/README.md#remote-buildkit-check) · [Pilot and rollback](docs/runner-compatibility.md#pilot-and-rollback) |
| Understand the proofs | [Original source checks](src/Runner.Rattle/tests/proof_sources.py) · [Production call inventory](src/Runner.Rattle/tests/proof_inventory.py) · [PR proof selection](docs/contribute.md#pull-request-proof-selection) · [Add a decision](docs/contribute.md#add-a-verified-decision) |
| Benchmark a runner change | [Stock and prior Rattle comparisons](docs/runner-rattle-benchmarks.md#paired-release-results) · [Fast local feedback](docs/runner-rattle-benchmarks.md#fast-local-feedback) · [Runtime and proof boundaries](docs/runner-rattle-benchmarks.md#runtime-and-proof-boundaries) |
| Study earlier optimizations within Rattle | [Rattle vs. Rattle](docs/runner-rattle-benchmarks.md#linux-runner-speed-comparison) · [Runtime samples](docs/res/runner-rattle-speed.csv) · [Reproduction](docs/runner-rattle-benchmarks.md#reproduce-the-runtime-comparison) |
| Maintain the fork | [Development and CI](docs/contribute.md) · [Port design](docs/contribute.md#maintaining-the-rattle-port) · [Dependencies and releases](docs/dependency-management.md) · [Scripts](scripts/README.md) · [Workflow reports](scripts/runner_baseline.py) · [Upstream design records](docs/adrs) |
