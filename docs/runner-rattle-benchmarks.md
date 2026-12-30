# Linux x64 Rattle benchmarks

For changes since the full proof suite merged, see the [Linux runner speed comparison](#linux-runner-speed-comparison) and [individual measurements](res/runner-rattle-speed.csv).

## Original runner and Rattle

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

## Linux runner speed comparison

This experiment compares two **native Linux x64 builds** of runner 2.339.0. The base is [the merge of the full proof suite](https://github.com/javaDevJT/runner/commit/da028377c109aa6d692e786a53a511aed702ebe9). The candidate is [the runtime change](https://github.com/javaDevJT/runner/commit/a49e1b0dfec429639884694bf42607be9500aa8e). Both used the earlier Release setting with the same Rattle development optimization budget. The [compiler comparison](#isolating-compiler-optimization) measures the separate effect of enabling all passes. The [earlier comparison](#one-shot-workflow-jobs) uses the C# runner as its baseline.

Across the ten workloads, median elapsed time fell by **20.3% to 77.5%**. With 16 Bash steps and full reporting it fell from 3.829 to 1.111 seconds (71.0%), and median CPU time fell by 70.1%. The largest reduction came from masking 12,000 lines. Checkout and cleanup had the smallest change. CLI startup medians increased by 0.01–0.02 ms.

[Download all 520 observations](res/runner-rattle-speed.csv) or [repeat the experiment](#reproduce-the-runtime-comparison). Each job row reports median elapsed seconds with the full observed range in parentheses, the ratio of the two medians, and median user plus system CPU seconds. Each build ran ten jobs per workload in a seeded, shuffled order.

| Workload | Base s (range) | Candidate s (range) | Base ÷ candidate | CPU s, base / candidate |
| --- | ---: | ---: | ---: | ---: |
| One Bash step | 0.856 (0.652–16.984) | 0.632 (0.322–1.295) | 1.35× | 0.252 / 0.152 |
| 16 Bash steps | 1.157 (0.975–1.515) | 0.700 (0.538–1.062) | 1.65× | 0.476 / 0.380 |
| One step with reporting | 1.027 (0.905–1.935) | 0.778 (0.615–1.330) | 1.32× | 0.640 / 0.343 |
| 16 steps with reporting | 3.829 (3.719–4.119) | 1.111 (0.868–1.719) | 3.45× | 2.098 / 0.627 |
| Wait for a busy worker | 4.258 (3.721–5.136) | 2.010 (1.823–5.662) | 2.12× | 0.670 / 0.386 |
| 300 expression lookups | 1.869 (1.413–3.985) | 1.101 (0.873–2.110) | 1.70× | 1.162 / 0.592 |
| 12,000 masked lines | 4.038 (3.839–4.583) | 0.907 (0.724–2.362) | 4.45× | 3.339 / 0.473 |
| 88,000 output lines | 3.968 (3.749–4.502) | 1.772 (1.195–2.293) | 2.24× | 1.552 / 0.714 |
| 96,000 background lines | 4.301 (3.669–4.455) | 1.923 (1.517–2.852) | 2.24× | 2.396 / 0.957 |
| Checkout and cleanup | 6.845 (6.753–7.404) | 5.459 (4.584–8.698) | 1.25× | 1.948 / 1.857 |

The December 29–30, 2026 runs used a shared host with variable disk load. The ranges include a 16.984-second one-step baseline run. A separate initial reporting series stopped on a baseline job that lacked a verified live feed. Both builds then passed two instrumented one-step checks each. The report uses the complete rerun of that series. All 200 recorded jobs passed their output checks.

### What the jobs test

- Each short Bash step writes and reads back a file and emits a unique marker. The reporting runs require workflow step updates, an authenticated live feed and finalized step and job archives. The check requires all three copies of each marker.
- The busy worker sleeps for 1.35 seconds during a held cancellation poll. A single-job listener can leave an idle poll on worker exit. Persistent listeners retain the full poll so another control message can arrive. The tests cover a delayed reply and a response split after its first byte.
- The expression job selects 300 individual strings from a 3,200-entry event and checks their values in Bash. Borrowing the source through the selection avoids copying the rest of the event for every lookup.
- The masking job adds 80 secrets and emits one per row. The output and background jobs exercise draining and log formatting. All three validate the full ordered rows in both archives. The background writer must signal a foreground reader through a FIFO after the burst, which requires the runner to drain both steps concurrently.
- The checkout job uses a pinned action against a local Git repository, validates the checkout and exercises cleanup. The archive fetch precedes timing.

A separate system call trace explains part of the reporting cost. For one Bash step with reporting, both listeners made 19 HTTP requests. Successful program launches across the listener and its children fell from 25 to 7 as SDK requests moved in process. The trace ran separately to keep instrumentation out of the timing samples. The [transport and process notes](runner-rattle.md) describe the fallback paths and the limits of the verified contracts.

### Cost of invoking curl

In a separate [18-job check](res/runner-rattle-transport.jsonl), the fixture delayed each HTTP request by 25 ms. Each job ran eight steps with reporting, made 55 requests and verified live and archived output. The same candidate finished **31.5% sooner** at the median using in-process libcurl than with the command-line fallback forced. This comparison includes any other differences between the two transport paths.

| Listener | Median elapsed seconds (range) | Median CPU seconds |
| --- | ---: | ---: |
| Baseline | 4.583 (4.020–5.290) | 1.613 |
| Candidate | 2.812 (2.343–3.526) | 0.636 |
| Candidate with command-line curl | 4.105 (3.849–4.822) | 1.552 |

Each of the six possible launch orders ran once. Local proof builds were also running during this check. The delay models a fixed service wait and excludes external network conditions.

### Startup and build details

These commands launch a fresh process without a workflow. Each build has 80 measured calls per command after eight warmups. The first two columns of timings are median and nearest-rank p95 elapsed milliseconds. The remaining columns are medians.

| Command | Base ms, median / p95 | Candidate ms, median / p95 | CPU ms, base / candidate | Peak MiB, base / candidate |
| --- | ---: | ---: | ---: | ---: |
| `--help` | 1.29 / 1.86 | 1.30 / 1.73 | 1.20 / 1.22 | 1.07 / 1.07 |
| `--version` | 1.28 / 1.76 | 1.30 / 1.63 | 1.19 / 1.21 | 1.07 / 1.07 |

Both releases used the same pinned Rattle toolchain, GCC 15.2.0 and the same embedded base commit. The candidate listener grew by 23,040 bytes. The listener and worker in each package are byte-identical. These SHA-256 digests identify the specific listener executables measured here.

| Build | Bytes | Listener SHA-256 |
| --- | ---: | --- |
| Base | 3,015,072 | `afc0a9de31883a0cca7b725f58fe159ab204c78daafd6247a1970ad31b4a4b88` |
| Candidate | 3,038,112 | `5722062bf16655cfcb442536fe093170a87f7b0b50e3ee606782ec516266f3ea` |

The listener and its descendants ran on logical CPU 14 of a shared AMD EPYC 7301 host with Linux 6.18.52, glibc 2.43, libcurl 8.18.0 and Python 3.14.4. The job clock covers listener launch through exit, including the worker, commands and reporting. Setup, archive downloads for the fixture, post-run checks and CPU time of the loopback server are excluded. Disk contention and scheduling can affect the elapsed time. The local measurements isolate runner overhead. Production gains will depend on network latency, the tools run by each workflow and which fast paths the host supports.

### Reproduce the runtime comparison

Build both revisions with the [same pinned toolchain](runner-rattle.md#build-and-check). Use the scripts from the checkout containing this report for **both** packages. The setup also needs a C compiler, Python 3.12 or newer, Git, Bash, awk, mkfifo, timeout, Node.js and OpenSSL. Only run trusted workflows on disposable capacity. The checkout fixture fetches a checksum-pinned action archive before timing and uses a local Git repository.

The following Bash commands start in the repository root. Change `cpu` to an allowed logical CPU. Install a compatible `libcurl.so.4` and use a kernel with `pidfd_open` to exercise both fast paths. The synthetic jobs start with a restricted environment.

```bash
set -euo pipefail
base=da028377c109aa6d692e786a53a511aed702ebe9
runtime=a49e1b0dfec429639884694bf42607be9500aa8e
work=$(mktemp -d)
cpu=14
mkdir "$work/source-base" "$work/source-candidate" "$work/base" "$work/candidate"
git archive "$base" | tar -xf - -C "$work/source-base"
git archive "$runtime" | tar -xf - -C "$work/source-candidate"
for build in base candidate; do
    source_dir="$work/source-$build"
    RUNNER_PACKAGE_DIR="$work/packages-$build" RUNNER_SOURCE_COMMIT="$base" \
        "$source_dir/src/dev.sh" package Release
    cp "$work/packages-$build"/actions-runner-linux-x64-*.tar.gz "$work/$build.tgz"
    tar -xzf "$work/$build.tgz" -C "$work/$build"
done

python3 scripts/benchmark-runner-startup.py "$work/base.tgz" "$work/candidate.tgz" \
    --cpu "$cpu" --samples 80 --warmup 8 > "$work/startup.json"
listeners=(--baseline "$work/base/bin/Runner.Listener" --rattle "$work/candidate/bin/Runner.Listener" --cpu "$cpu")
jobs=("${listeners[@]}" --trials 10 --timeout 120)
python3 scripts/benchmark-runner-job.py "${jobs[@]}" --steps 1 16 > "$work/jobs.jsonl"
python3 scripts/benchmark-runner-job.py "${listeners[@]}" --steps 1 --reporting --trials 2 --timeout 120 >/dev/null
python3 scripts/benchmark-runner-job.py "${jobs[@]}" --reporting --steps 1 16 > "$work/reporting.jsonl"
for workload in busy context masking output background; do
    python3 scripts/benchmark-runner-job.py "${jobs[@]}" --reporting \
        --workload "$workload" >> "$work/reporting.jsonl"
done
python3 scripts/check-runner-checkout.py "${listeners[@]}" \
    --benchmark-trials 10 --timeout 180 > "$work/checkout.jsonl"
python3 scripts/runner_benchmark_samples.py --runtime "$work" > "$work/speed.csv"

python3 scripts/benchmark-runner-job.py "${listeners[@]}" --reporting --steps 8 \
    --compare-curl 25 --trials 6 --timeout 120 > "$work/transport.jsonl"
```

### Isolating compiler optimization

On full-suite pull requests the Linux package job runs `./src/dev.sh compare-optimizer Release` after packaging. Both listeners use the same commit, Linux C flags, dependencies, pinned toolchain and reviewed foreign assumptions. The normal Release verdict requests all Rattle passes (`-O3`). The temporary control uses the compiler's development budget. Both disable fallback to a lower optimization level. The comparison fails if the executables are identical or their revisions or assumptions disagree. Only the Release build can enter the package.

The comparison uses the package's Node 24 executable to prepare the temporary registration key for each job. Key generation and conversion finish before the listener timer starts.

The [job fixture](../scripts/benchmark-runner-job.py) checks a reporting job with 16 steps, 300 expression lookups, 12,000 masked lines and 88,000 output lines. It warms each build once for each workload and alternates which build runs first in six measured pairs. It pins the runner to one available CPU. Search the Linux build log for `Optimizer medians` to compare elapsed and child CPU seconds for `budget` and `o3`. The individual measurements include the pair number. Job results, output and reporting checks are mandatory. Timings are observations because the workers share resources.
