# Linux x64 Rattle benchmarks

See the [paired Release results against stock](#paired-release-results) and the separate measurements for [secret registration](#registering-secrets), [large log uploads](#large-log-uploads), [progress reporting](#setup-and-first-step) and [console startup](#results-console-startup). The [earlier speed study](#linux-runner-speed-comparison) includes the original compiler optimization experiment.

## What changed

* **Startup.** A process trace of a Bash job showed a Node process importing the JIT key before the worker started. The ordinary path now decodes the envelope in Rattle and uses the installed OpenSSL provider. The [configuration fixture](../src/Runner.Rattle/tests/configuration_smoke.py) checks the Node invocation count and compares the resulting PEM bytes against the fallback on the same key.
* **Live logs.** The reader searches backward for the last newline in new bytes, retains the incomplete tail and reuses its buffer. It copies only lines admitted to the preview or recovery journal. Dropped lines still advance the line number, and workflow commands still update the mask set. A [shutdown check](#results-console-shutdown) reduces long waits after the last live message on short jobs.
* **Redaction and JSON.** An exact index shares each literal with the ordered mask list. The worker computes a secret’s encodings only the first time it arrives as an original. The literal filter checks adjacent byte pairs to rule out impossible matches. Exact substring matching still decides what to redact. Both the redactor and JSON writer append contiguous runs of unchanged text in bulk.
* **Step setup.** The default shell reuses the first successful Bash lookup. Context decoding reserves space using the received sequence or dictionary length.
* **Job memory.** The listener compares the two packaged executables in 32 KiB blocks and releases its decoded context before dispatch. The worker moves decoded fields into the job context and can [reuse the event encoding](runner-rattle.md#workflow-event-files) while still replacing the file for each invocation.
* **Reporting.** The [worker](runner-rattle.md#step-progress) pairs adjacent successful foreground completions with eligible starts, including [setup and the first step](#setup-and-first-step). It copies the job environment once per refresh and searches for overrides only when applying the step overlay.

## Paired Release results

### Packaged runner against stock

![Median elapsed time for stock GitHub and Rattle with live and archived logs, with and without added delay](res/runner-results-release.svg)

Rattle finished sooner in **24 of 24 pairs**. For 16 Bash steps, median duration fell from 3.402 to 0.640 seconds on loopback. Adding 25 ms to each HTTP request narrowed the advantage from 81.2% to 53.3%. These short synthetic jobs measure runner overhead. Queueing, provisioning and the time spent in a real build can dominate a production workflow.

Each cell shows the stock GitHub v2.339.0 median followed by Rattle. The one-step job used ephemeral JIT registration. The 16-step job saved its registration. Compare within each row because the registration modes differ.

| Bash steps | Added delay (ms) | Elapsed (s) | CPU (s) | Rattle wins |
|---:|---:|---:|---:|---:|
| 1 | 0 | 3.070 → 0.257 | 2.265 → 0.244 | 6/6 |
| 1 | 25 | 3.636 → 0.607 | 2.354 → 0.250 | 6/6 |
| 16 | 0 | 3.402 → 0.640 | 2.828 → 0.501 | 6/6 |
| 16 | 25 | 5.452 → 2.545 | 2.777 → 0.488 | 6/6 |

The [48 measured jobs](res/runner-results-release.jsonl) ran 408 scripts. Both runners delivered every expected workspace file, live marker, step log and combined job log. On the delayed 16-step workload, Rattle made **79 HTTP calls versus 73–74 for stock**. Stock sent 32 progress snapshots in two POSTs. Rattle delivered all 34 progress records in 18 POSTs to show each step’s start before execution. See [setup and first step](#setup-and-first-step) and [retry behavior](runner-rattle.md#step-progress).

The verified Release at `cc522bdb98213fa17e1594fd7cbda98e8104a253` includes [console startup](#results-console-startup), [console shutdown](#results-console-shutdown) and both progress changes. Listener SHA-256 is `b85cfcf29ca6e853f9c4a2c87bba1a2e70d89f6cafa2f00a3061cc03ae1709d4`. Each scenario used a fresh tmpfs workspace per job, one checked warmup per runner and six measured pairs alternating launch order. See the [stock archive and host](#scope-and-provenance), [reproduction commands](#reproduce-the-paired-comparison) and [previous Release comparison](https://github.com/javaDevJT/runner/blob/9f3b965902227081e2c120b05df06eb327ac4adf/docs/runner-rattle-benchmarks.md#packaged-runner-against-stock).

### One-step JIT startup with live logs

![One Bash step with an ephemeral or saved JIT registration on Linux x64](res/runner-jit-import.svg)

Each job ran one Bash step and had to produce the expected workspace file, live console marker and archived log. With ephemeral registration, median elapsed time was 89.0% lower than stock GitHub and 43.4% lower than the preceding Rattle build that already reuses event encoding. The [48 measurements](res/runner-jit-import.jsonl) exclude one checked warmup per executable and comparison. Entries show the reference median followed by updated Rattle. Wins count pairs where updated Rattle finished sooner.

| Reference | Registration | Elapsed (s) | CPU (s) | Wins |
|---|---|---:|---:|---:|
| GitHub v2.339.0 | Ephemeral | 3.317 → 0.364 | 2.474 → 0.276 | 8/8 |
| Rattle before the sync change | Ephemeral | 0.481 → 0.273 | 0.273 → 0.257 | 8/8 |
| Rattle before both changes | Saved | 0.334 → 0.401 | 0.263 → 0.259 | 1/8 |

A fresh, update-disabled ephemeral listener imports its settings and private key under `/tmp`. They have no use after the process exits. The listener still writes both files, checks write errors and renames the settings file, but omits two disk syncs for this initial import only. That saves time waiting for storage. The benefit depends on the filesystem and contention. A process killed before cleanup can leave private files behind. A later invocation creates a new directory.

In a Linux syscall trace the updated listener issued zero file syncs for temporary JIT and mounted-file imports and two for saved JIT and migration, including migration of an ephemeral identity. Injecting an I/O error separately at each saved-import sync stopped all four cases before the first service call and left no partial installation. The Linux unit test checks error handling on a device that rejects sync. File persistence and crash recovery remain outside the formal proof.

The control with a saved registration keeps both file syncs. Its reference predates both the event and JIT changes. Median wall time was 19.9% higher in this run. This control is sensitive to storage latency. See the [one-step control from the preceding comparison](#repeated-webhook-payloads) for the earlier timings and repeat runs.

To check that result, I repeated the saved-registration comparison in [two sets of 16 pairs](res/runner-jit-storage.jsonl). The updated runner finished first in 8 of 16 pairs on each filesystem. The median went from 0.392 to 0.382 s on disk and 0.362 to 0.294 s on tmpfs. Each launch used the same absolute executable and work folder layout. For the tmpfs set, only the listener’s working directory moved to a fresh private directory in `/dev/shm`. The harness checked that the saved settings and key were there on exit. The repeat does not establish a consistent speedup for saved registrations.

Each row in the table used eight alternating pairs, logical CPU 14 and a fresh tmpfs work directory. The package directories and `/tmp` remained on ordinary storage. The ephemeral comparisons use GitHub v2.339.0 and `9598fba9` as references. The saved comparison uses `da9ee73c`. The verified candidate is `20d153c2f4121776c1510a8409ff215b2d2010a4`, listener SHA-256 `d8a17e8deee430d74eeb8df0a01778f808efefa77bc567c73e7c28fba4d69d32`. The [fast comparison](#fast-local-feedback) took 14.86 seconds including the incremental build. It is excluded from the Release timings. During development the baseline Node helper missed the live-console deadline on two warmup attempts. A subsequent warmed development run and all measured Release pairs passed the live check with the original deadline.

### Repeated webhook payloads

![Job duration, CPU time and per-process memory through the first step for 48 Bash steps](res/runner-event.svg)

Each of 48 Bash scripts checked the start of the event file, overwrote it with a different marker and left a numbered output. The next script had to see the original again. The event had 6,200 nested entries. The worker reused the encoded bytes and still replaced the file before each script. These jobs ran without the optional Results service to isolate setup and event delivery. The one-step control used ordinary reporting and no large event.

Each cell shows the reference median followed by the updated Rattle median. Faster pairs count jobs where the updated runner finished sooner.

| Reference | Steps | Elapsed (s) | CPU (s) | Listener (MiB) | Worker (MiB) | Faster pairs |
|---|---:|---:|---:|---:|---:|---:|
| GitHub v2.339.0 | 48 | 11.336 → 1.499 | 8.895 → 1.244 | 121.8 → 19.2 | 129.7 → 12.9 | 6/6 |
| Previous Rattle | 48 | 1.633 → 1.539 | 1.428 → 1.304 | 26.5 → 19.2 | 13.8 → 12.8 | 4/6 |
| Previous Rattle | 1 | 0.316 → 0.464 | 0.255 → 0.264 | — | — | 0/6 |

Compared with stock GitHub v2.339.0, the updated runner took 86.8% less elapsed time on the large event. Only the comparison with the previous Rattle build isolates this set of changes. There, median user CPU fell from 0.286 s to 0.187 s, lower in all six pairs. System CPU dominated the job and varied substantially. Elapsed time ranged from 1.182 to 2.011 s before and 1.015 to 1.949 s after. The clearest gains were lower user CPU time and lower listener memory. Wall time improved in four of six pairs.

The one-step control used a JIT configuration with `Ephemeral=false`. Its first six updated jobs were all slower. In [32 more pairs](res/runner-event-control.jsonl), 16 with the binary arguments reversed and 16 in the original order, the updated runner won 14. Across all 38 pairs, median wall time increased from 0.452 to 0.473 s and median CPU fell from 0.275 to 0.271 s. The control shows a possible startup cost. In a separate trace, time before the first OAuth request ranged from 76 ms to 2.85 s. The worker comparison and event writes occur after that request. Timing alone cannot establish the cause.

The first script read each parent process’s Linux `VmHWM` counter. These are independent peak resident sizes through that checkpoint. They cannot be added to get a job peak. Time and CPU span the full listener process and children. The [36 measurements](res/runner-event.jsonl) use logical CPU 14, fresh tmpfs workspaces, a checked warmup per package and six alternating pairs per comparison. Each comparison had its own candidate runs.

These measurements use the verified event optimization package, before the temporary JIT import change. The package at `9598fba92a40154482fb68c5860d2116c3580e4c` has listener SHA-256 `8b84f29b3d4e3713f243c40b0bd66720fe347fb40de737f8c9c12cea4b0e4f87`. Previous Rattle here is the `da9ee73c` package described below. See [stock package details](#scope-and-provenance) and [local reproduction](#fast-local-feedback).

### Fewer progress requests

The first [timing study](#what-happens-when-the-service-is-slower) identified progress reporting as a source of extra round trips. The follow-up changes how the worker groups records. It leaves the authentication, blob transfers, masks and live feed unchanged.

![Measured job duration for stock GitHub and Rattle with separate or paired updates](res/runner-progress.svg)

In this first experiment, Rattle sent **34 progress records in 19 requests** for 16 Bash steps, down from 34 requests. Fifteen boundaries between steps each saved a POST. With 25 ms added to every accepted HTTP request, the median job finished 386 ms sooner (12.8%). A one-step job has no such boundary. Both versions sent four progress requests there, and the paired version was 9 ms slower at the median. [Pairing setup with the first start](#setup-and-first-step) subsequently removed one more request in both workloads.

| Reference | Bash steps | Added delay | Reference seconds | Paired seconds | Faster pairs |
|---|---:|---:|---:|---:|---:|
| Rattle separate | 1 | 0 ms | 0.429 | 0.438 | 3/6 |
| Rattle separate | 16 | 0 ms | 0.649 | 0.611 | 5/6 |
| Rattle separate | 16 | 25 ms | 3.019 | 2.633 | 5/6 |
| GitHub v2.339.0 | 16 | 0 ms | 4.505 | 0.624 | 6/6 |
| GitHub v2.339.0 | 16 | 25 ms | 6.639 | 2.750 | 6/6 |

The [60 measured jobs](res/runner-progress.jsonl) used a fresh tmpfs work directory per job, logical CPU 14 and the default upload protocol. Each row compares medians of six alternating pairs after a checked warmup per executable. Each reference has its own candidate runs. Faster pairs count jobs where the paired version finished first. The harness required all script effects, live markers and archived logs. Timing covers listener launch through exit. Service delay is synthetic and includes the WebSocket handshake.

For the 16-step job, total Rattle HTTP requests fell from 94 to 79 on loopback and from 95 to 80 with added delay. Stock used 79–104 and 74–75 total requests, respectively. Stock coalesces progress snapshots and used 2–3 progress requests in either case. Rattle preserves separate start and completion records.

These counts cover successful requests. A lost reply can trigger a retry of the same pair with the original change order. A terminal rejection can cost two updates at the receiver. The [worker](runner-rattle.md#step-progress) keeps final step results and sends subsequent progress individually. The [delivery test](../src/Runner.Rattle/tests/protocol_smoke.py) drops a reply after reading both records and checks the retry body, later orders and each script’s effects.

The paired Release package was built at `da9ee73cf1eebd8b8c86a43265ebe66c4aad1d8c`. Its listener SHA-256 was `f6174306406065ef7ff658313983557675b4b6e305dafdbebbffd575cd3b8414`. “Rattle separate” used the earlier `308f8b77` runtime with the `b91c6378` stamp. See [package details](#scope-and-provenance) for the reference binaries. The earlier studies below predate progress pairing.

### Startup and logging before progress pairing

![Median elapsed and CPU seconds for stock and Rattle](res/runner-paired-linux.svg)

Times are medians in seconds from six measured jobs per runner. “Faster pairs” counts pairs in which the candidate took less wall time. Percentages compare unrounded medians within a row. The [120 individual measurements](res/runner-paired-linux.csv) include launch order and HTTP call counts. Each job starts a fresh process. The sample excludes one checked warmup per runner and workload.

### Against GitHub's Linux x64 runner

| Workload | Stock wall | PR wall | Wall change | Faster pairs | Stock CPU | PR CPU | CPU change |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 Bash step | 3.298 | 0.369 | −88.8% | 6/6 | 2.505 | 0.263 | −89.5% |
| 16 Bash steps | 3.882 | 0.670 | −82.7% | 6/6 | 3.016 | 0.549 | −81.8% |
| 300 expressions | 5.296 | 0.501 | −90.5% | 6/6 | 3.346 | 0.304 | −90.9% |
| 12,000 masked lines | 6.053 | 0.445 | −92.6% | 6/6 | 3.737 | 0.324 | −91.3% |
| 88,000 log lines | 6.858 | 0.851 | −87.6% | 6/6 | 3.766 | 0.479 | −87.3% |

### Against the previous Rattle package

The prior Rattle package already included full compiler optimization. Only the Bazel module lockfile changed under `src/Runner.Rattle` between that package and this branch’s base. The candidate ran again in each pair, so its times differ from those in the stock experiment.

| Workload | Prior wall | PR wall | Wall change | Faster pairs | Prior CPU | PR CPU | CPU change |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 Bash step | 0.407 | 0.298 | −26.8% | 4/6 | 0.290 | 0.243 | −15.9% |
| 16 Bash steps | 0.662 | 0.603 | −8.9% | 5/6 | 0.540 | 0.488 | −9.6% |
| 300 expressions | 0.288 | 0.248 | −13.7% | 4/6 | 0.221 | 0.180 | −18.6% |
| 12,000 masked lines | 0.462 | 0.435 | −6.0% | 5/6 | 0.367 | 0.305 | −17.0% |
| 88,000 log lines | 0.839 | 0.836 | −0.4% | 3/6 | 0.527 | 0.460 | −12.8% |

### How stable was the log result?

In the first six 88,000-line pairs the new package used less CPU every time, but won only three wall-time comparisons. The [16 additional pairs](res/runner-output-recheck.jsonl) used the same protocol and CPU. Their median elapsed times were 0.831 s for the prior package and 0.765 s for the candidate. Across all 22 pairs the candidate used less CPU in **22/22** and finished sooner in **12/22**. The CPU saving is more consistent than the elapsed-time improvement. The original table above retains all six initial pairs.

### What happens when the service is slower?

The 16-step jobs issued 94 HTTP requests on Rattle and 77–87 on stock in the main comparison. A separate [18-job check](res/runner-service-delay.jsonl) added 25 ms to each accepted HTTP request, including the WebSocket handshake. This fixture uses regular temporary storage. It exercises all six launch orders of three configurations once each. The table uses the complete run. An earlier interrupted attempt stopped after 13 jobs and is excluded.

| 16 steps with reporting | Median wall seconds | Median CPU seconds | Requests per job |
|---|---:|---:|---:|
| Stock v2.339.0 | 5.518 | 2.856 | 74–75 |
| Rattle candidate | 2.969 | 0.546 | 95 |
| Rattle candidate with command-line curl | 4.186 | 1.752 | 95 |

This earlier candidate took 46.2% less wall time than stock here. It sent step updates individually. The [follow-up](#fewer-progress-requests) measures the reduction in requests with a matched comparison on tmpfs.

### Scope and provenance

Elapsed time starts just before launching the listener and ends when it exits. CPU time counts the listener and children, including the shell. Both exclude fixture setup and external validation. The stock and Rattle jobs use the same synthetic messages, but can make different service calls. These measurements include the work each runner performs locally. They exclude provisioning, GitHub queueing and real network latency. Workflows dominated by builds or downloads will see a smaller percentage change.

* Linux x64, AMD EPYC 7301. The listener and its children shared logical CPU 14. The loopback servers ran outside that affinity restriction. The test container had an eight-CPU quota and a 24 GiB memory limit. Each job used a fresh tmpfs work directory. Package trees and diagnostics were on regular storage.
* [Stock v2.339.0](https://github.com/actions/runner/releases/tag/v2.339.0), revision `13844c3ec5197013b6e4d18e8931a5abaf4d6c37`. Linux x64 archive SHA-256 `f0838d46be1acab720e7d01fdb60ff7b3b5b6c763c3de9d045aadfcbbb4a1599`. The [source pin for the proofs](runner-github-protocol.md) is a different revision.
* [Previous Rattle package](https://github.com/javaDevJT/runner/actions/runs/53003990786), revision `b35471e5d1928d683cf44a9c52718d4448c332a4`. Archive SHA-256 `240486bc4206562a9732b705dfb0161f6f03030cf00bb25487de3b4eddf40e84`.
* The locally built Release package used the runtime sources committed in `308f8b7781aa206623a43d87a4cf48f41d32bc71` and the normal verified listener target. Its embedded stamp is the checkout base `b91c63786054d73b15908d86c406891dc4912ae4` because the build started before commit. Listener SHA-256 `c8feaeea4d5fca8cc015644d105a942bc494ab12d80e0db0fdfb81c439744471`.

The [reproduction commands](#reproduce-the-paired-comparison) run both comparisons. The development target below is for iteration only.

## Registering secrets

![Median listener and child CPU time against GitHub and the previous Rattle release](res/runner-mask-registration.svg)

Registering 2,000 distinct masks used **72.9% less CPU** in [Rattle f7409acc](https://github.com/javaDevJT/runner/commit/f7409accb66d0e5d037253da41100b6f00c30d22) than in [Rattle 72d6c8d7](https://github.com/javaDevJT/runner/commit/72d6c8d78a042ac1ddebec4add74f60d3b1f41a1). Median elapsed time fell from 0.924 to 0.341 seconds. The updated package finished sooner in all six pairs. That comparison isolates this revision. The stock comparison includes earlier changes to startup, logging and reporting.

The worker used to search every earlier literal when registering each value or encoding. The new ordered map makes membership checks logarithmic in the number of entries. It shares the string allocation with the append-only scan list, at the cost of additional index entries. If a derived value later becomes an original, the worker expands it once and keeps its existing scan position. Redaction still checks the actual bytes and merges overlapping matches.

| Baseline | Workload | Baseline CPU (s) | Updated CPU (s) | CPU change | Lower CPU | Elapsed (s) |
|---|---|---:|---:|---:|---:|---:|
| GitHub v2.339.0 | 2,000 masks | 5.116 | 0.233 | -95.5% | 6/6 | 6.695 → 0.320 |
| GitHub v2.339.0 | 12,000 masked lines | 3.190 | 0.269 | -91.6% | 6/6 | 5.426 → 0.323 |
| GitHub v2.339.0 | One Bash step | 2.110 | 0.218 | -89.6% | 6/6 | 2.886 → 0.315 |
| Rattle 72d6c8d7 | 2,000 masks | 0.867 | 0.235 | -72.9% | 6/6 | 0.924 → 0.341 |
| Rattle 72d6c8d7 | 12,000 masked lines | 0.268 | 0.266 | -0.6% | 5/6 | 0.334 → 0.306 |
| Rattle 72d6c8d7 | One Bash step | 0.214 | 0.211 | -1.5% | 5/6 | 0.332 → 0.291 |

The [stock comparison](res/runner-mask-stock.jsonl) and [previous Release comparison](res/runner-mask-prior.jsonl) each contain 36 measured jobs. Each row uses six pairs after a warmup of both binaries. The harness alternates launch order on logical CPU 14, uses a fresh tmpfs workspace, and enables live and archived reporting on loopback. Times are medians from listener launch to exit, including child processes. Changes use unrounded medians. The shared host can affect elapsed time. For example, the updated package took 0.276–1.210 seconds for 2,000 masks in the stock comparison.

The 2,000-mask job prints only three probes to emphasize registration. The 12,000-line job registers 80 masks and repeatedly exercises redaction. The plain Bash step adds no workflow masks. Compared with the previous Rattle package, CPU time changed by less than 2% on the latter two jobs. These results give little evidence of a speedup there. Production workloads may use very different numbers of secrets.

Run the [fast local comparison](#fast-local-feedback) with `--workload mask-setup --reporting`. To reproduce the table, use the [paired package commands](#fast-local-feedback) with six trials and run `--workload mask-setup`, `--workload masking` and `--steps 1` separately, each with `--reporting`.

## Large log uploads

![Median job duration with normal storage replies and without interim replies, against GitHub and previous Rattle](res/runner-upload-continue.svg)

The [stock comparison](res/runner-upload-stock.jsonl) and [previous Release comparison](res/runner-upload-prior.jsonl) used the same updated package, `72d6c8d78a042ac1ddebec4add74f60d3b1f41a1`. Its listener SHA-256 is `114093f88d4ca38a2cc9c6726cbeee9338faa52775293def3859b258a2f72132`. The [earlier Release](#packaged-runner-against-stock) differs in the upload headers. See [signed Results uploads](runner-rattle.md#signed-results-uploads) for failure handling.

Times are medians in seconds. The CPU column shows the baseline followed by the updated Release. A win means the updated Release finished sooner in the same pair.

| Baseline | Storage | Baseline wall | Updated wall | CPU | Wins |
|---|---|---:|---:|---:|---:|
| GitHub v2.339.0 | Normal replies | 12.548 | 1.611 | 4.891 → 0.474 | 6/6 |
| GitHub v2.339.0 | No interim 100 | 10.606 | 1.517 | 4.982 → 0.549 | 6/6 |
| Rattle cc522bdb | Normal replies | 1.299 | 1.235 | 0.464 → 0.477 | 4/6 |
| Rattle cc522bdb | No interim 100 | 10.053 | 3.081 | 0.581 → 0.522 | 6/6 |

The worker already has a signed storage URL and the complete masked log page. For these PUTs and step summaries, it [suppresses curl’s implicit header](https://curl.se/libcurl/c/CURLOPT_HTTPHEADER.html). This avoids [waiting for an interim HTTP 100 response](https://everything.curl.dev/http/post/expect100.html) before sending a large body. If storage rejects a grant early, more bytes can be in flight. The worker still checks the final response before posting metadata.

The previous Rattle Release asked for `100 Continue` **eight times per job** when the fixture withheld the interim reply, four times for each archive. Stock and updated Rattle both requested zero. The update cut median time by **69.4%** against the prior Rattle build on this path. Its advantage over stock also reflects earlier changes. When storage replied normally, the updated package beat the previous one in four of six pairs. The normal runs varied from 0.774 to 3.223 seconds across the two Rattle versions. The evidence supports eliminating a specific wait. It gives no estimate of how often a production endpoint omits this response.

Each row used one warmup per runner and six alternating pairs on CPU 14 with fresh tmpfs workspaces. The [harness](../scripts/benchmark-runner-job.py) verified the live marker, workspace side effect and all 88,000 ordered lines in both the step and job archives. Both runners used the Azure SDK upload protocol against the loopback service, without an added delay. The host shared its CPU quota with other builds during the experiment. Compare within each row. Wall times include scheduling delays, while CPU times cover the listener and its children. The two baseline experiments ran separately, so their updated Rattle medians differ.

### Direct uploads

The [direct upload samples](res/runner-upload-direct.jsonl) repeat the 88,000-line job without `--azure-sdk`. They compare [cc522bdb](#packaged-runner-against-stock) with [f7409acc](#registering-secrets), which also includes the mask index change. Both archives and the live marker passed in all 24 measured jobs. An earlier warmup missed the live marker before any pairs were collected. The complete run used the same checks and timeout.

| Baseline | Storage | Baseline wall | Updated wall | CPU | Wins |
|---|---|---:|---:|---:|---:|
| Rattle cc522bdb | Normal replies | 1.163 | 1.083 | 0.428 → 0.442 | 3/6 |
| Rattle cc522bdb | No interim 100 | 8.852 | 0.801 | 0.447 → 0.419 | 6/6 |

With normal replies neither build won consistently. When storage read the request body without first sending `100 Continue`, the earlier build requested eight handshakes per job and the updated build requested none. Median elapsed time fell by **91.0%** on that path.

GitHub v2.339.0 produced no valid direct timing. In this fixture its [direct client](https://github.com/actions/runner/blob/v2.339.0/src/Sdk/WebApi/WebApi/ResultsHttpClient.cs#L323-L345) created a `StringContent` with a content type and then added another `Content-Type`. Both archive creations raised `FormatException` before the PUT. The fixture rejected the subsequent appends to missing blobs. The stock comparisons above use the SDK path for both runners.

### Reproduce the upload comparison

Use [freshly unpacked packages](#fast-local-feedback) and an allowed CPU. Set `baseline` and `candidate` to their respective `bin/Runner.Listener` paths. Repeat with the other baseline. An omitted `ignored_continue_requests` field means the storage fixture replies normally. Zero means it was configured to skip the interim reply and saw no request for one.

```bash
upload=(python3 -Bu scripts/benchmark-runner-job.py --paired --workload output
    --baseline "$baseline" --rattle "$candidate" --cpu "$cpu" --work-root /dev/shm
    --reporting --azure-sdk --trials 6 --timeout 150)
"${upload[@]}"
"${upload[@]}" --ignore-continue
```

For the direct comparison, omit `--azure-sdk` and set `--timeout 180`. For a fast development check, use `./src/dev.sh benchmark --baseline "$baseline" --cpu "$cpu" --work-root /dev/shm --workload output --reporting --azure-sdk --ignore-continue`. The packaged [regression check](../scripts/check-runner-large-logs.py) tests the actual PUT headers and final responses without a timing threshold.

## Setup and first step

The worker reports setup starting immediately. If setup succeeds and the first step can start immediately, one POST carries both setup completion and that step’s start. The script waits for the send to finish. A job-start hook, a dynamic first step or a prior delivery error keeps the records separate. See [delivery and retry behavior](runner-rattle.md#step-progress).

This saved one HTTP request in **all 120 pairs**. One-step jobs sent four progress records in three POSTs. Sixteen-step jobs sent 34 in 18. All [240 measured jobs](res/runner-setup-progress.jsonl) passed the checks for script effects, live output and both archives. On the one-step job with 25 ms of delay per request the median fell by 19.4 ms. Whole-job timings varied more than that on several longer workloads.

Each row shows the previous and updated Rattle medians in milliseconds. Wins count pairs where the updated job exited sooner. The first four rows used the standard harness. The last four also timed the interval from the initial setup POST to the POST containing the first script’s start.

| Registration | Steps | Added delay (ms) | Elapsed (ms) | Setup to first start (ms) | Wins |
|---|---:|---:|---:|---:|---:|
| Ephemeral | 1 | 0 | 255.7 → 255.2 | — | 10/24 |
| Ephemeral | 1 | 25 | 630.4 → 611.0 | — | 17/24 |
| Saved | 16 | 0 | 613.0 → 705.4 | — | 3/8 |
| Saved | 16 | 25 | 2540.0 → 2546.5 | — | 4/8 |
| Saved | 16 | 25 | 2541.7 → 2542.3 | 73.0 → 42.5 | 6/12 |
| Saved | 16 | 0 | 607.6 → 576.5 | 44.4 → 41.6 | 9/16 |
| Ephemeral | 16 | 0 | 536.3 → 541.6 | 44.0 → 40.5 | 7/16 |
| Ephemeral | 16 | 25 | 2505.5 → 2464.5 | 71.7 → 43.6 | 9/12 |

For the delayed saved-registration jobs, the setup interval fell by 30.5 ms but time to the initial setup request rose from 302.3 to 323.4 ms at the median. Total time was essentially flat. On loopback the two saved-registration rounds even changed direction. The reliable benefit here is one fewer round trip. The small samples do not establish a consistent whole-job speedup.

The [fast builds](#fast-local-feedback) used CPU 14, fresh tmpfs workspaces and the same Node 24 executable. Each row alternated launch order after a checked warmup per arm. The traced runs sampled the monotonic clock just before listener launch and at entry to each progress route after the configured delay. The first, second (previously third) and final progress requests delimit the three intervals in the raw rows. The timer includes client work between requests.

Both builds carried the base commit stamp. The listener SHA-256 was `ac7fa3c1678e337814408c04d39f638ffa3f75c6953842f5dadc882f6087ddfc` at `9f3b9659` and `fbe76a292e5c254969538cc2d895b6dbd891026e83e5197a558251dc64b1b3b0` with the code in `cc522bdb`.

## Results console startup

Starting the local Node helper during the first setup update saved **36 ms at the median** with 25 ms of added delay per request. Across both rounds, the median went from 669.5 to 633.5 ms. The new build finished sooner in 45 of 48 pairs. Without added delay the median went from 276.0 to 267.7 ms, with 31 wins in 48 pairs.

The [worker](runner-rattle.md#live-console) waits for the setup request to finish and for a readiness byte on a private socket before sending the feed configuration. The helper then connects to the remote feed. Both builds made 19 requests and sent all four progress records. All [192 measured jobs](res/runner-console-startup.jsonl) produced the expected workspace file, live marker, step log and job log.

Each row shows the previous Rattle build followed by the updated build, in milliseconds. The second round reversed the delay order. Each row had one warmup per build, then 24 alternating pairs. P90 uses the nearest rank. The final column counts pairs in which the updated job finished sooner.

| Added delay per request | Pairs | Median job | P90 job | Median CPU | P90 last message to Close | Wins |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 24 | 282.3 → 271.2 | 351.5 → 325.8 | 261.9 → 255.5 | 3.2 → 2.7 | 16/24 |
| 25 | 24 | 671.3 → 642.0 | 711.0 → 712.9 | 269.8 → 265.0 | 60.2 → 63.6 | 21/24 |
| 25 | 24 | 668.6 → 630.5 | 679.3 → 643.2 | 263.4 → 253.7 | 59.1 → 64.1 | 24/24 |
| 0 | 24 | 270.4 → 265.1 | 310.8 → 319.0 | 251.6 → 250.9 | 2.3 → 2.4 | 15/24 |

The first round included two unusually slow updated jobs of 924 and 894 ms, with 909 and 544 ms of CPU time respectively. Other local checks ran during part of that round. The repeat ran without those checks and retained the median improvement. The slowest jobs and P90 did not consistently improve. The data do not identify the cause of the outliers.

Both builds used the [fast target](#fast-local-feedback) on logical CPU 14, ephemeral JIT registration, one Bash step and a fresh tmpfs workspace. Two earlier warmups with a separate cold copy of Node missed the baseline's console deadline. The measured layouts shared the same Node 24 executable by hard link. The deadline and live checks stayed enabled. The previous build at `07a0eee1` had listener SHA-256 `dd31f1fb96014d66008b05d9eadd97c18957922b10e54ed27a63ecc36b947722`. The development build with the code in `4ba917ee` had SHA-256 `ac7fa3c1678e337814408c04d39f638ffa3f75c6953842f5dadc882f6087ddfc`.

To reproduce, use the [console shutdown command](#results-console-shutdown) with `--trials 24` for each delay in the order `0 25 25 0`. Each block of 48 rows in the raw file corresponds to one command.

## Results console shutdown

![Last live message to WebSocket Close in 48 matched one-step job pairs](res/runner-console-drain.svg)

Some one-step jobs finish before the Results WebSocket opens. After the queued messages go out, the final write can still be pending when the helper checks the socket. The [helper](../src/Runner.Rattle/src/live_console.rt) now checks once more on the next event loop turn. It keeps the 100 ms poll and the existing shutdown deadline for a slow socket. It still waits for the local helper to be ready before sending credentials or log data.

These are [96 development runs](res/runner-console-drain.jsonl) comparing the previous helper with the updated one. Each job ran a single Bash step with ephemeral JIT registration and live and archived logs. Each arm passed a warmup before the alternating pairs. Both arms made 19 requests including all four progress updates. All times are milliseconds. P90 is the value at rank `ceil(0.9 × pairs)` in each sorted arm.

| Added delay per request | Pairs | Median job | P90 job | Median CPU | P90 last message to Close |
|---:|---:|---:|---:|---:|---:|
| 0 | 32 | 280.5 → 280.3 | 381.2 → 306.9 | 257.4 → 259.1 | 85.6 → 2.3 |
| 25 | 16 | 670.2 → 677.6 | 706.9 → 726.1 | 268.4 → 274.4 | 65.3 → 62.7 |

With no added delay, 9 of the 32 previous runs took at least 50 ms between receiving the last message and the Close frame. No updated run took that long. The median job time barely changed. With added delay, the updated job median rose by 7.4 ms and the slowest updated run took 1.170 s. This change helped the slower loopback jobs. The data do not show a general CPU or network speedup.

The fixture uses a monotonic clock at the receiving end. The interval can include remaining work such as uploading the step log. It is not a measurement of network latency. The harness omits `console_tail_ms` on reconnect or when it sees no Close frame. The [late handshake test](../scripts/check-runner-live-logs.py) holds the upgrade until the step log has been archived and requires the masked messages in order, exactly once, and a Close frame. Timing has no pass threshold.

The [fast target](#fast-local-feedback) built both executables. The reference at `efc7fa50` had listener SHA-256 `0985db95c1916cfcccc1ba4015be669e4eedb507741c839f2315bf01d075ef4c`. The updated executable built with the transport in `92b0b28e` had SHA-256 `9727699d48c94428a9b5d454b3b90cf6ebe25d682fd03a727d0e651174a0427a`. These trials are separate from the stock and Release comparisons above. To repeat with two fresh layouts, run from the repo root with `before` and `after` set to their listener paths and `cpu` set to an available logical CPU (14 here).

```bash
for delay in 0 25; do
    trials=32
    if [ "$delay" = 25 ]; then trials=16; fi
    python3 scripts/benchmark-runner-job.py --paired --baseline "$before" --rattle "$after" \
        --workload ephemeral --reporting --cpu "$cpu" --work-root /dev/shm \
        --request-delay-ms "$delay" --trials "$trials"
done
```

## Fast local feedback

Start with the [Linux build prerequisites](runner-rattle.md#build-and-check) and a freshly unpacked baseline. Never use a registered installation. Even `Runner.Listener --version` can create `_diag` in a stock package, which makes the harness reject it. If that happens, extract the verified archive into a fresh directory. From the repository root, choose a CPU from the process's allowed set and run one workload.

```bash
cpu=$(python3 -c 'import os; print(min(os.sched_getaffinity(0)))')
baseline=/absolute/path/to/fresh/bin/Runner.Listener
./src/dev.sh benchmark --baseline "$baseline" --cpu "$cpu" \
    --work-root /dev/shm --workload masking --reporting
```

Use `--steps 1` in place of `--workload masking` for a single Bash step. Add `--workload ephemeral` to use temporary registration. For example, `--workload ephemeral --steps 1 16` runs both job sizes without saving an installation. The default ephemeral workload still runs one step. The first build needs the pinned toolchain and dependencies. Subsequent runs reuse Bazel outputs. In one warm run after a revision change, the incremental build took 7.97 seconds. The complete command took 13.56 seconds including two warmups and four measured masking jobs.

For a reporting change, check the request sequence and cancellation behavior directly after building. With a warm cache, the three-step benchmark below took 15.31 seconds, including 9.40 seconds for the development build. The second command reuses that build and includes two real HTTP retry delays of about 11 seconds each. The fixture drops one reply during setup and another in a separate job between foreground steps.

```bash
./src/dev.sh benchmark --baseline "$baseline" --cpu "$cpu" --work-root /dev/shm \
    --steps 3 --reporting --request-delay-ms 5
python3 -B src/Runner.Rattle/tests/protocol_smoke.py \
    src/Runner.Rattle/bazel-bin/benchmark/bin/Runner.Listener --results-delivery-only
```

The [manual target](../src/Runner.Rattle/BUILD.bazel) joins development objects directly and builds a minimal listener, worker, Node 24 and hashFiles layout. It skips the Release verdict, packaging and image builds. Its purpose is to find regressions quickly. Compare two verified packages before drawing performance conclusions. The PR package test runs both the fast and Release paths on `masking` and `mask-setup` and requires correct results from both, with no timing threshold.

Use `--workload mask-setup --reporting` to isolate registration of 2,000 synthetic secrets. The script generates the marker suffix at runtime so the stock runner can display the script safely. The harness requires all three probes to arrive in order and fully redacted in the live console, the step archive and the job archive. For sustained output, `--workload masking --reporting` registers 80 secrets and checks 12,000 lines in both archives.

`--work-root` moves only each job's fresh working directory to the specified directory. Omit it if tmpfs is too small. The package copies and diagnostic files stay under the normal temporary directory. For hard links, use a `TMPDIR` on the same filesystem as the extracted packages. Keep ample free space for log bursts and leave the packages untouched throughout a run.

The [harness](../scripts/benchmark-runner-job.py) starts loopback services and supplies synthetic JIT credentials and a fresh job. Paired mode checks a warmup for each binary, then runs an even number of measured pairs, alternating which binary goes first. The default is two pairs. Each measured row has a pair number and records wall time, child CPU time, CPU affinity, request count and checked side effects. Reporting runs check step updates, an authenticated live marker per step and the step and job archives. The masking and output jobs additionally verify every expected row in order in both archives.

For a one-step JIT job, use `--workload ephemeral --reporting` to set `Ephemeral=true` and `DisableUpdate=true`. The harness checks for leftover Rattle installation state, live messages and archived logs after each launch. Use `--steps 1 --reporting` to keep `Ephemeral=false` and exercise the file syncs. Both commands run one job per invocation of the listener.

Use `--workload event` for the 48-step event job. The first Bash script reads `Name`, `PPid` and `VmHWM` from the Linux process status files of its worker and listener. Run it where both are visible to the script under their packaged names. Use a fresh package for each side and repeat with the other baseline.

```bash
python3 -Bu scripts/benchmark-runner-job.py --paired --baseline "$baseline" \
    --rattle "$candidate" --cpu "$cpu" --work-root /dev/shm --workload event \
    --trials 6 --timeout 150
```

To check reporting with a fixed delay, use two unpacked packages and the same logical CPU. This command runs 16 Bash steps with 25 ms added to every accepted HTTP request, including the WebSocket handshake. Set the delay to zero for ordinary loopback. The development layout also accepts these options through `./src/dev.sh benchmark`.

```bash
python3 -Bu scripts/benchmark-runner-job.py --paired --baseline "$baseline" \
    --rattle "$candidate" --cpu "$cpu" --work-root /dev/shm --steps 16 \
    --reporting --request-delay-ms 25 --trials 6 --timeout 120
```

`workflow_step_update_requests` counts progress POSTs. `workflow_step_records` counts records in their request bodies. For each synthetic Rattle step the harness checks one start followed by one completion. Stock can combine snapshots before it sends them. Both runners must deliver the live markers, archives and expected script effects.

### Reproduce the paired comparison

Set `stock` and `candidate` to the absolute paths of their freshly extracted `bin/Runner.Listener` files. Use the same `cpu` as in the quick check above, or pick another available core. If necessary, set `LD_LIBRARY_PATH` to a directory with the stock runtime's ICU libraries. To repeat the packaged reporting comparison, run the following from the repository root.

```bash
set -euo pipefail
export NODE="$(dirname "$(dirname "$candidate")")/externals/node24/bin/node"
job=(python3 -Bu scripts/benchmark-runner-job.py --paired --baseline "$stock"
    --rattle "$candidate" --reporting --cpu "$cpu" --trials 6 --work-root /dev/shm)
for delay in 0 25; do
    "${job[@]}" --workload ephemeral --request-delay-ms "$delay"
    "${job[@]}" --steps 16 --request-delay-ms "$delay"
done
```

For the earlier workload suite, also set `prior` to a previous Rattle package's `bin/Runner.Listener` and use a new output directory.

```bash
set -euo pipefail
out=$(mktemp -d)
export NODE="$(dirname "$(dirname "$candidate")")/externals/node24/bin/node"
compare_jobs() {
    local baseline=$1
    local -a job=(python3 -Bu scripts/benchmark-runner-job.py
        --baseline "$baseline" --rattle "$candidate" --cpu "$cpu"
        --paired --trials 6 --work-root /dev/shm --timeout 120)
    "${job[@]}" --steps 1 16 --reporting
    "${job[@]}" --workload context
    "${job[@]}" --workload masking --reporting
    "${job[@]}" --workload output --reporting --azure-sdk
}
compare_jobs "$stock" > "$out/stock.jsonl"
compare_jobs "$prior" > "$out/prior.jsonl"
python3 -B scripts/runner_benchmark_samples.py "$out" --paired --trials 6 > "$out/jobs.csv"

# Repeat only the long log comparison, separate from the primary samples.
python3 -Bu scripts/benchmark-runner-job.py --baseline "$prior" --rattle "$candidate" \
    --cpu "$cpu" --paired --trials 16 --work-root /dev/shm --timeout 120 \
    --workload output --reporting --azure-sdk > "$out/output-recheck.jsonl"

# Six permutations of stock, Rattle and Rattle with command-line curl.
python3 -Bu scripts/benchmark-runner-job.py --baseline "$stock" --rattle "$candidate" \
    --cpu "$cpu" --steps 16 --reporting --trials 6 --compare-curl 25 --timeout 120 \
    > "$out/service-delay.jsonl"
```

For the 88,000-line job, `--azure-sdk` sets `system.github.results_upload_with_sdk` in the synthetic message and switches the loopback service to the matching upload protocol for both runners. See [direct uploads](#direct-uploads) for the stock client's default behavior. All other reporting jobs use the default protocol. The expression job checks 300 environment values selected from a 3,200-entry event and runs without the reporting service.

The [CSV exporter](../scripts/runner_benchmark_samples.py) checks pair order, workload, reporting mode, SDK selection, CPU affinity and step evidence before combining the two comparisons. `baseline` identifies the experiment. Each candidate row belongs only to its own experiment. Within a workload, `pair` and `order` identify the two launches.

## Runtime and proof boundaries

The inventory for this revision covers 48 runtime modules, 23 production libraries, 347 decisions, 685 named postconditions and 1,194 mutation cases. The [reference models](runner-github-protocol.md) separately cover 710 libraries and 3,770 functions at the pinned C# revision. These counts describe modeled decisions. They do not establish end-to-end equivalence for every GHES release, operating system or service response.

* The [registration model](../src/Runner.Rattle/github_protocol/mask_encoders/README.md) separates appending a literal from expanding an original. It assumes exact lookup and fixed encoders. [Runtime tests](../src/Runner.Rattle/src/action_commands.rt) cover promotion of derived forms, case, multiline inputs, late additions and overlapping matches. The proof does not cover the map implementation or memory allocation.

* The [upload models](../src/Runner.Rattle/github_protocol/uploads/README.md) cover grants, page order, sealing and metadata. Curl’s implicit headers, interim replies and transmission timing are outside the proof. The [large log fixture](../scripts/check-runner-large-logs.py) checks actual headers, bodies and final acknowledgements for the packaged runner.
* The [event replay proof](../src/Runner.Rattle/github_protocol/event_replay/README.md) models repeated writes with intervening edits. It assumes the payload identity. The [action fixtures](../src/Runner.Rattle/tests/action_resolution_smoke.py) test actual bytes, replacement of a symlink, large payloads and write failures. The memory bound, byte comparison and filesystem behavior have no formal proof.
* The [pairing rule](../src/Runner.Rattle/wire_rules/src/lib.rt) proves the eligibility decision given the caller's observations. The [reporting fixture](../src/Runner.Rattle/tests/protocol_smoke.py) checks ordering, visibility before execution, environment refresh, cancellation during the send and continued delivery after rejection. The proof assumes the observed readiness and identities and does not cover timing or the remote receiver.
* The listener, worker and workflow decisions run in Rattle. The [stream rule](../src/Runner.Rattle/stream_rules/src/lib.rt) now scans backward to the last complete record. Its [loop invariant](../src/Runner.Rattle/stream_rules/proofs/Invariants.antt) preserves the original prefix specification. The caller's partial buffer, queue allocations, literal filter and JSON writer have regression tests. The proof of the prefix rule alone does not cover those callers.
* The [process adapter](../src/Runner.Rattle/process.c) and [HTTP adapter](../src/Runner.Rattle/http_process.c) implement Linux process control and transport. The production inventory checks 18 foreign imports. Their implementations, the compiler backend, linker and host libraries remain trusted. Native tests exercise failures and resource cleanup.
* The [JIT importer](../src/Runner.Rattle/src/jit.rt) uses Rattle for the ordinary configuration and key serialization path. [Migration tests](../src/Runner.Rattle/tests/configuration_smoke.py) cover that boundary. The DER encoding, OpenSSL key import and compatibility path through Node have no end-to-end theorem.
* The package retains the shell entry points, bundled Node runtimes, JavaScript hashFiles helper and the host tools used by jobs. Replacing those interfaces could change action behavior. Measurements include the processes each job actually starts.
* Node also provides [live WebSocket framing and TLS](../src/Runner.Rattle/src/live_console.rt), [pattern masking](../src/Runner.Rattle/src/mask_hints.rt), [problem matching](../src/Runner.Rattle/src/problem_matcher.rt) and [legacy decryption](../src/Runner.Rattle/src/legacy_crypto.rt). The JIT change keeps the existing packaged Node check so an incomplete installation still fails before accepting work. A reporting job can start Node even when the JIT key importer does not.

The [compatibility limits](runner-compatibility.md#limits) include interactive debugger setup, optional connectivity probes, support bundles and differences in regular expression behavior. These jobs do not qualify those features. The [workload checklist](runner-compatibility.md#workload-checks-still-open) identifies checks that still need a compatible service or project.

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
