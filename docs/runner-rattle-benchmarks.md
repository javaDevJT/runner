# Linux x64 Rattle benchmarks

This baseline compares a proof-checked Rattle build with the original C# runner built from the same repository. The Rattle archive was 34.3% smaller on download and contained 37.3% fewer uncompressed bytes. Median `Runner.Listener --version` time on this host was 1.26 ms versus 280.21 ms.

## Package size

| Metric | Original | Rattle | Reduction |
| --- | ---: | ---: | ---: |
| Compressed release archive | 142.7 MB | 93.7 MB | 34.3% |
| Regular files in the expanded archive | 421.6 MB | 264.4 MB | 37.3% |

Sizes use decimal MB. Expanded size sums the regular-file byte counts in the archive. It excludes filesystem allocation overhead and files generated after installation. The `bin` directory went from 84.8 MB to 2.41 MB. The packages also differ in which Node support files they bundle.

## Listener CLI startup

| Command | Metric | Original | Rattle |
| --- | --- | ---: | ---: |
| `--version` | Median elapsed time | 280.21 ms | 1.26 ms |
| `--version` | P95 elapsed time | 310.16 ms | 1.40 ms |
| `--version` | Median CPU time | 182.42 ms | 1.17 ms |
| `--version` | Median peak RSS | 30.43 MiB | 1.05 MiB |
| `--help` | Median elapsed time | 283.20 ms | 1.27 ms |
| `--help` | P95 elapsed time | 352.67 ms | 1.53 ms |

Both version commands returned `2.339.0`. The original help command printed 36 lines and Rattle printed 6. These measurements cover starting a fresh listener process, running the specified CLI command, and exiting. The native RSS reading is near the measurement reference of 1.04 MiB for `/bin/true`.

A separate run with four logical CPUs available to each process reproduced the startup difference. Median `--version` time was 267.34 ms for the original and 1.25 ms for Rattle over 40 samples per runner.

## One-shot workflow jobs

| Workload | Original median (range) | Rattle median (range) | Original / Rattle |
| --- | ---: | ---: | ---: |
| One Bash step | 2.82 s (2.74–2.88) | 0.50 s (0.47–0.90) | 5.66× |
| 16 Bash steps | 3.22 s (3.14–3.27) | 1.28 s (1.24–1.72) | 2.51× |

Both listeners used the normal `run --once --jitconfig` entry point against the same loopback broker and run service. Each Bash step wrote a small marker and read it back. The harness verified every marker, the successful completion request, and each listener's exit status before including a sample. Elapsed time begins at listener launch and ends at exit, including session creation, job execution, result submission, and shutdown. Artifact extraction and trial staging occur outside the timed interval.

The fixture makes an empty broker poll wait for job completion or up to two seconds. This avoids introducing a tight polling loop while a worker runs. The fixture received 13–24 requests per original one-step job, 13–21 per original 16-step job, and eight per Rattle job at either size. The timings describe one-shot shell jobs over loopback on this host. A persistent listener and workflows using remote actions or Docker exercise different paths.

Each workload used 10 measured jobs per runner in a seeded shuffled order. The listener and its descendants ran on logical CPU 14. The broker ran on the same host with its inherited affinity. Earlier smoke runs warmed the filesystem cache.

## How to reproduce

Both artifacts were built in Release mode for Linux x64. The original was built from the pre-port source at `55f52e57985ab40b2bce0e5747564787525abaae` with .NET SDK 8.0.428. Its archive SHA-256 was `ede3169767f4d960f0c90b506f7e72c7422425217254c8f6ea97bce674bd949a`. The Rattle archive SHA-256 was `06406a0c545b2b1160acf57ad0792a315a5b99647344043634583dab09f867d3`.

The host ran Ubuntu 26.04.1 LTS with Linux `6.18.52-production+truenas` on an AMD EPYC 7301. Both variants used the same library search environment with Ubuntu ICU 78.2 available to the original runner. The startup test used one logical CPU on a shared host, 10 warm-ups per runner and command, then 80 measured runs per runner and command. Each measurement used a new process with a warm filesystem cache. The two runners alternated which went first. The timer used a monotonic clock across launch and exit, discarded stdout and stderr, and recorded child CPU time and peak RSS from Linux `wait4`.

On Linux x64 with a C compiler and Python 3.12 or newer, pass both locally built release archives to [the startup harness](../scripts/benchmark-runner-startup.py). Choose a logical CPU available on your host.

```sh
python3 scripts/benchmark-runner-startup.py \
  /path/to/original/actions-runner-linux-x64-2.339.0.tar.gz \
  _package/actions-runner-linux-x64-2.339.0.tar.gz \
  --cpu 12 --warmup 10 --samples 80 > startup.json
```

For the four-CPU repeat, run the same command under `taskset --cpu-list 16-19`, omit `--cpu 12`, and use `--samples 40`.

For the workflow comparison, unpack both archives into fresh directories and use [the job harness](../scripts/benchmark-runner-job.py). It requires Node.js, OpenSSL, and Bash. If the original runner needs ICU from a custom location, add `--icu-library-path /path/to/icu/lib`.

```sh
python3 scripts/benchmark-runner-job.py \
  --baseline /path/to/original/bin/Runner.Listener \
  --rattle /path/to/rattle/bin/Runner.Listener \
  --cpu 14 --steps 1 16 --trials 10 --timeout 30 > jobs.jsonl
```

To build the original archive, use a separate checkout of the pre-port commit and run `./dev.sh layout Release linux-x64` followed by `./dev.sh package Release linux-x64` from its `src` directory. Follow the [Rattle build guide](runner-rattle.md#build-and-check) for the replacement archive. The [published 2.339.0 release](https://github.com/actions/runner/releases/tag/v2.339.0) came from an earlier commit and was excluded from the timing comparison.
