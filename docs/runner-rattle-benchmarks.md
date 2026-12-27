# Linux x64 Rattle benchmarks

The original runner took 6.16 seconds at the median to check out a small local repository, verify its contents and run cleanup. Rattle took 3.53 seconds. For 16 Bash steps with live and archived reporting, the medians were 4.15 and 3.56 seconds. These are one-host measurements of runner overhead. Network latency, builds and cache traffic can dominate production jobs.

[Download the 580 baseline observations](res/runner-rattle-samples.csv), [inspect the 12 rehearsal timings](res/runner-pilot-samples.csv) or [reproduce the baseline](#how-to-reproduce). The measurements are from December 22, 2026.

## One-shot workflow jobs

The table gives median elapsed seconds with the observed range in parentheses. The last column gives median CPU seconds for the original and Rattle, in that order. Each runner executed ten jobs per workload in a seeded, shuffled order.

| Workload | Original elapsed | Rattle elapsed | Original ÷ Rattle | CPU seconds |
| --- | ---: | ---: | ---: | ---: |
| One Bash step | 2.76 (2.71–2.90) | 0.52 (0.48–0.80) | 5.26× | 2.00 / 0.19 |
| 16 Bash steps | 3.17 (3.14–3.24) | 1.26 (1.22–1.32) | 2.52× | 2.57 / 0.37 |
| One Bash step with reporting | 2.85 (2.83–2.89) | 0.80 (0.73–0.84) | 3.55× | 2.12 / 0.46 |
| 16 Bash steps with reporting | 4.15 (3.23–4.33) | 3.56 (3.50–3.95) | 1.17× | 2.70 / 1.60 |
| Checkout, verification and post step | 6.16 (5.36–6.88) | 3.53 (3.50–3.90) | 1.75× | 3.53 / 1.50 |

The 16-step reporting results overlap. Four of the ten original runs finished faster than the fastest Rattle run. Six finished slower than the slowest Rattle run. The medians alone can obscure that variation.

The harness starts a fresh listener for each job and waits for it to exit. Timing includes authentication, session establishment, job acquisition, execution, reporting and cleanup. Both listeners use `run --once --jitconfig`. Installation copies, synthetic JIT key generation and verification of the results are outside the timer. CPU time is the change in child process usage recorded by the harness. The launcher pins the listener and its descendants to logical CPU 14 and leaves the fixture server on its original CPU set.

- Each Bash step writes, reads and checks a numbered file. The harness checks the files again after a successful job.
- Reporting adds a loopback Results Service and an authenticated WebSocket. The harness checks for progress updates and requires every step's marker on the live connection and in both the step and job archives. Both runners use the same service fixture. For the 16-step workload with reporting, the fixture handled 75–84 HTTP requests for the original and 93 for Rattle. That extra traffic can cost more when the server is remote.
- The checkout test runs [actions/checkout v7.0.1](https://github.com/actions/checkout/tree/3d3c42e5aac5ba805825da76410c181273ba90b1) with a local Git remote, followed by a Bash step and the action's post handler. It verifies the selected ref, commit, checked-out content and cleanup of authentication headers. Downloading and verifying the action fixture happens before timing. Resolving, transferring over loopback and preparing the action in the job are timed.

These jobs run on local HTTP services with synthetic credentials. They cannot measure GitHub queue times, private pool admission, an actual repository clone over the internet or throughput on a persistent listener.

## Checkout and reporting rehearsal

In six paired runs, Rattle used **30.7% less elapsed time** and **35.1% less CPU time** at the median. Its times were lower in every pair. This is a separate local experiment using the workload prepared for the private runner pilot.

| Measurement | Original median (range) | Rattle median (range) |
| --- | ---: | ---: |
| Elapsed seconds | 10.29 (9.39–12.38) | 7.13 (6.82–7.95) |
| CPU seconds | 6.84 (6.68–6.88) | 4.44 (4.34–4.60) |

The original source build at `55f52e57985ab40b2bce0e5747564787525abaae` and Rattle at `2090214e6cdb1f425b038d7654ad099d569c45d7` each ran the same job on logical CPU 12. The launcher alternated which listener ran first. Each job checked its identity in a startup hook, checked out the Rattle revision from a local Git remote with [checkout v7.0.1](https://github.com/actions/checkout/tree/3d3c42e5aac5ba805825da76410c181273ba90b1), set an environment variable and step output, masked a marker and ran [prepare-report](https://github.com/javaDevJT/actions-commons/tree/fa71b1ea17b5da6344f7ef6d33a32a3f0c83d591/actions/prepare-report). The final step checked the README hash, revision, outputs and generated reports, then wrote a job summary.

The [paired samples](res/runner-pilot-samples.csv) include the host launcher through listener exit, including checkout cleanup. Extraction, service startup and synthetic JIT configuration generation happened before timing. The job used loopback endpoints and locally staged action archives. These results exclude fleet scheduling and internet transfers. The baseline exporter processes only the five baseline workloads and startup measurements.

## Listener CLI startup

The two elapsed columns give median / 95th percentile milliseconds. CPU and peak resident set size are medians, shown as original / Rattle. RSS covers the CLI process for that command.

| Logical CPUs | Command | Original ms | Rattle ms | CPU ms | Peak RSS MiB |
| --- | --- | ---: | ---: | ---: | ---: |
| 12 | `--version` | 270.71 / 307.85 | 1.26 / 1.45 | 179.65 / 1.17 | 30.47 / 1.05 |
| 12 | `--help` | 272.89 / 299.81 | 1.28 / 1.35 | 182.14 / 1.19 | 30.45 / 1.05 |
| 16–19 | `--version` | 275.28 / 294.52 | 1.26 / 1.59 | 181.31 / 1.17 | 30.43 / 1.05 |
| 16–19 | `--help` | 270.66 / 295.15 | 1.23 / 1.51 | 177.23 / 1.14 | 30.49 / 1.05 |

The timer uses `posix_spawn`, `CLOCK_MONOTONIC` and `wait4`. Each command had ten warm-ups per runner followed by 80 measured launches on CPU 12 and a separate 40-launch repeat on CPUs 16–19. The order alternates within pairs. The median `/bin/true` reference was 0.89 ms on CPU 12 and 0.96 ms on CPUs 16–19. No timer cost was subtracted. Both listeners printed `2.339.0` for `--version`. The original printed 36 help lines and Rattle printed seven. CLI startup measures neither job execution nor service readiness.

## Package size

| Metric | Original | Rattle | Reduction |
| --- | ---: | ---: | ---: |
| Compressed archive | 142.7 MB | 94.6 MB | 33.7% |
| Expanded regular files | 421.6 MB | 267.0 MB | 36.7% |

MB uses decimal units. Expanded size sums regular file entries in each archive. Both packages include Node runtimes. The original includes a .NET runtime. The Rattle package includes two byte-identical copies of the native program so process supervisors can distinguish `Runner.Listener` from `Runner.Worker`. Both copies count toward the totals.

## How to reproduce

Both packages were built in Release mode on a shared AMD EPYC 7301 host running Ubuntu 26.04.1 LTS, Linux `6.18.52-production+truenas`. The same library search path made ICU 78.2 available to both listeners. The timed reference is the locally built original. A rebuild can produce different archive checksums, especially when the source revision changes. The [compatibility suite](runner-compatibility.md) separately tests the checksum-pinned GitHub release.

| Package | Source | Archive SHA-256 |
| --- | --- | --- |
| Original | [55f52e5](https://github.com/actions/runner/commit/55f52e57985ab40b2bce0e5747564787525abaae) | `ede3169767f4d960f0c90b506f7e72c7422425217254c8f6ea97bce674bd949a` |
| Rattle | [95f37e8](https://github.com/javaDevJT/runner/commit/95f37e8ee70b91b83ab13e67ca5b73d4c9a2a383) | `ab0cb47e6b0b13979d10fcc0fb463146e7c2dd2efc3ae0f291f343036398421d` |

Use the benchmark scripts from the revision containing this report. The table identifies the exact packages measured. Build the original in a separate checkout of the pre-port commit with .NET SDK 8.0.428. From its `src` directory run `./dev.sh layout Release linux-x64` followed by `./dev.sh package Release linux-x64`. Use [the native build instructions](runner-rattle.md#build-and-check) for Rattle.

The [startup harness](../scripts/benchmark-runner-startup.py), [job harness](../scripts/benchmark-runner-job.py) and [checkout check](../scripts/check-runner-checkout.py) require Linux x64, a C compiler, Python 3.12 or newer, Bash, Git, Node.js and OpenSSL. Select logical CPUs available to your process. Set `LD_LIBRARY_PATH` if the original needs an extra ICU directory. Run only trusted packages on disposable capacity. The scripts execute each listener and its workflow actions with your account's privileges. Use fresh extractions for the job tests. Even `--help` can create `_diag` in the original runner directory. Keep CLI checks in a separate copy until all jobs finish.

```bash
original=/path/to/original/_package/actions-runner-linux-x64-2.339.0.tar.gz
native=_package/actions-runner-linux-x64-2.339.0.tar.gz
python3 scripts/benchmark-runner-startup.py "$original" "$native" \
  --cpu 12 --warmup 10 --samples 80 > startup.json
taskset --cpu-list 16-19 python3 scripts/benchmark-runner-startup.py "$original" "$native" \
  --warmup 10 --samples 40 > startup-four.json

work=$(mktemp -d)
mkdir "$work/original" "$work/rattle"
tar -xzf "$original" -C "$work/original"
tar -xzf "$native" -C "$work/rattle"
export NODE="$work/rattle/externals/node24/bin/node"
listeners=(--baseline "$work/original/bin/Runner.Listener" --rattle "$work/rattle/bin/Runner.Listener" --cpu 14)
python3 scripts/benchmark-runner-job.py "${listeners[@]}" \
  --steps 1 16 --trials 10 --timeout 30 > jobs.jsonl
python3 scripts/benchmark-runner-job.py "${listeners[@]}" \
  --steps 1 16 --trials 10 --timeout 30 --reporting > reporting.jsonl
python3 scripts/check-runner-checkout.py "${listeners[@]}" \
  --benchmark-trials 10 > checkout.jsonl
python3 scripts/runner_benchmark_samples.py . > samples.csv
```

The [CSV exporter](../scripts/runner_benchmark_samples.py) checks the five timing files before writing any rows. Run it in a directory containing the outputs listed above or replace `.` with the directory path. Use `--trials` if you changed the number of jobs per runner and workload.

In the [sample data](res/runner-rattle-samples.csv), `order` is the measured launch order within each workload and CPU selection. Blank fields indicate a metric that the harness did not collect. For the job rows, divide milliseconds by 1,000 to recover seconds. The 95th percentile uses nearest rank.
