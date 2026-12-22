# Linux x64 Rattle benchmarks

The original runner took 5.74 seconds at the median to check out a small local repository, verify its contents and run cleanup. Rattle took 3.54 seconds. For 16 Bash steps with live and archived reporting, the medians were 4.16 and 3.54 seconds. These are one-host measurements of runner overhead. Network latency, builds and cache traffic can dominate production jobs.

[Download all 580 observations](res/runner-rattle-samples.csv) or [reproduce the comparison](#how-to-reproduce). The measurements are from December 22, 2026.

## One-shot workflow jobs

The table gives median elapsed seconds with the observed range in parentheses. The last column gives median CPU seconds for the original and Rattle, in that order. Each runner executed ten jobs per workload in a seeded, shuffled order.

| Workload | Original elapsed | Rattle elapsed | Original ÷ Rattle | CPU seconds |
| --- | ---: | ---: | ---: | ---: |
| One Bash step | 2.77 (2.75–2.89) | 0.53 (0.46–1.22) | 5.22× | 2.04 / 0.19 |
| 16 Bash steps | 3.18 (3.17–3.25) | 1.24 (1.21–1.36) | 2.58× | 2.58 / 0.35 |
| One Bash step with reporting | 2.91 (2.87–2.97) | 0.74 (0.71–0.89) | 3.93× | 2.18 / 0.44 |
| 16 Bash steps with reporting | 4.16 (3.25–4.29) | 3.54 (3.48–3.83) | 1.18× | 2.73 / 1.57 |
| Checkout, verification and post step | 5.74 (4.89–6.86) | 3.54 (3.49–3.85) | 1.62× | 3.53 / 1.47 |

The harness starts a fresh listener for each job and waits for it to exit. Timing includes authentication, session establishment, job acquisition, execution, reporting and cleanup. Both listeners use `run --once --jitconfig`. Installation copies, synthetic JIT key generation and verification of the results are outside the timer. CPU time is the change in child process usage recorded by the harness. The launcher pins the listener and its descendants to logical CPU 14 and leaves the fixture server on its original CPU set.

- Each Bash step writes, reads and checks a numbered file. The harness checks the files again after a successful job.
- Reporting adds a loopback Results Service and an authenticated WebSocket. The harness checks for progress updates and requires every step's marker on the live connection and in both the step and job archives. Both runners use the same service fixture. Their requests differ. For the 16-step workload with reporting, the fixture handled 75–86 HTTP requests for the original and 93 for Rattle. That extra traffic can cost more when the server is remote.
- The checkout test runs [actions/checkout v7.0.1](https://github.com/actions/checkout/tree/3d3c42e5aac5ba805825da76410c181273ba90b1) with a local Git remote, followed by a Bash step and the action's post handler. It verifies the selected ref, commit, checked-out content and cleanup of authentication headers. Downloading and verifying the action fixture happens before timing. Resolving, transferring over loopback and preparing the action in the job are timed.

These jobs run on local HTTP services with synthetic credentials. They cannot measure GitHub queue times, private pool admission, an actual repository clone over the internet or throughput on a persistent listener.

## Listener CLI startup

The two elapsed columns give median / 95th percentile milliseconds. CPU and peak resident set size are medians, shown as original / Rattle. RSS covers the CLI process for that command.

| Logical CPUs | Command | Original ms | Rattle ms | CPU ms | Peak RSS MiB |
| --- | --- | ---: | ---: | ---: | ---: |
| 12 | `--version` | 270.15 / 299.92 | 1.26 / 1.44 | 180.68 / 1.17 | 30.54 / 1.04 |
| 12 | `--help` | 270.79 / 304.44 | 1.28 / 1.35 | 181.28 / 1.18 | 30.46 / 1.05 |
| 16–19 | `--version` | 286.59 / 309.51 | 1.27 / 1.49 | 192.72 / 1.18 | 30.49 / 1.05 |
| 16–19 | `--help` | 273.48 / 297.17 | 1.24 / 1.37 | 184.17 / 1.15 | 30.44 / 1.04 |

The timer uses `posix_spawn`, `CLOCK_MONOTONIC` and `wait4`. Each command had ten warm-ups per runner followed by 80 measured launches on CPU 12 and a separate 40-launch repeat on CPUs 16–19. The order alternates within pairs. The median `/bin/true` reference was 0.88 ms on CPU 12 and 0.88 ms on CPUs 16–19. No timer cost was subtracted. Both listeners printed `2.339.0` for `--version`. The original printed 36 help lines and Rattle printed seven. CLI startup measures neither job execution nor service readiness.

## Package size

| Metric | Original | Rattle | Reduction |
| --- | ---: | ---: | ---: |
| Compressed archive | 142.7 MB | 93.8 MB | 34.2% |
| Expanded regular files | 421.6 MB | 264.8 MB | 37.2% |

MB uses decimal units. Expanded size sums regular file entries in each archive. Both packages include Node runtimes. The original includes a .NET runtime. Comparing only the files named `Runner.Listener` would compare a .NET entry point with the complete native executable.

## How to reproduce

Both packages were built in Release mode on a shared AMD EPYC 7301 host running Ubuntu 26.04.1 LTS, Linux `6.18.52-production+truenas`. The same library search path made ICU 78.2 available to both listeners. The timed reference is the locally built original. A rebuild can produce different archive checksums, especially when the source revision changes. The [compatibility suite](runner-compatibility.md) separately tests the checksum-pinned GitHub release.

| Package | Source | Archive SHA-256 |
| --- | --- | --- |
| Original | [55f52e5](https://github.com/actions/runner/commit/55f52e57985ab40b2bce0e5747564787525abaae) | `ede3169767f4d960f0c90b506f7e72c7422425217254c8f6ea97bce674bd949a` |
| Rattle | [103e11c](https://github.com/javaDevJT/runner/commit/103e11c42fcb09039ef4d0aee286f365f8223d21) | `44f4b9d50387d887a84711b6fd8b79f7311f767d97e9e77657ada4949d64954c` |

Build the original in a separate checkout of the pre-port commit with .NET SDK 8.0.428. From its `src` directory run `./dev.sh layout Release linux-x64` followed by `./dev.sh package Release linux-x64`. Use [the native build instructions](runner-rattle.md#build-and-check) for Rattle.

The [startup harness](../scripts/benchmark-runner-startup.py), [job harness](../scripts/benchmark-runner-job.py) and [checkout check](../scripts/check-runner-checkout.py) require Linux x64, a C compiler, Python 3.12 or newer, Bash, Git, Node.js and OpenSSL. Select logical CPUs available to your process. Set `LD_LIBRARY_PATH` if the original needs an extra ICU directory. Run only trusted packages on disposable capacity. The scripts execute each listener and its workflow actions with your account's privileges.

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
```

In the [sample data](res/runner-rattle-samples.csv), `order` is the measured launch order within each workload and CPU selection. Blank fields indicate a metric that the harness did not collect. For the job rows, divide milliseconds by 1,000 to recover seconds. The 95th percentile uses nearest rank.
