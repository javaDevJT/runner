# Linux x64 Rattle runner

The Linux x64 package contains the native listener and worker. It supports Runner Admin and legacy GitHub Enterprise registration, just-in-time startup, encrypted legacy jobs, broker migration, and cancellation. The worker runs shell steps, Node actions, composites, and Docker actions from registry images or Dockerfiles. It supports Docker job and service containers, workflow expressions, environment files, action commands, step progress, redacted logs, and step summaries.

Use the [compatibility matrix](runner-compatibility.md) to choose a pilot workload. Proofs cover decisions derived from the original C# sources. The packaged runner exercises the service and operating system boundaries in isolated tests. A service-specific pilot is still needed for features that depend on GitHub.com, a particular GHES release, or a cluster.

## Build and check

Install Bazelisk, GCC, GNU binutils (including `ld.bfd` and `readelf`), Git, Bash, curl, libcurl and its development headers (7.80 or newer, `libcurl4-openssl-dev` on Ubuntu), OpenSSL, GNU tar, gzip, and Python 3 on x86-64 Linux. The default build fetches Anthropic's Rattle source at `3237c1496bb7566637d2bacf51c67d8c984d4e56` and a SHA-256-pinned, community-built compiler that requires AVX2. To supply a locally built compiler, set `RATTLE_DIR` to the pinned checkout's `rattle/` module directory containing `MODULE.bazel` and `build/rattle`. [Bazelisk installation](https://github.com/bazelbuild/bazelisk) · [Rattle source build](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source) · [Compiler binary](https://github.com/Abreto/rattle-prebuilt/releases/tag/build-3237c1496)

The runner links with GNU BFD to discard unused weak imports that GNU gold retains on Ubuntu 24.04. The [package test](../src/Runner.Rattle/tests/smoke.sh) checks the [glibc 2.35 startup requirement](start/envlinux.md) and lists the symbols that require an unsupported version.

The proof checks read the original C# sources at `55f52e57985ab40b2bce0e5747564787525abaae` without executing them. Use a checkout whose history includes that commit. For an exported source tree, set `RUNNER_UPSTREAM_ROOT` to the absolute path of a separate copy of that revision containing `src/`. The [export helper](../src/Runner.Rattle/tests/export_reference.sh) lists the required directories. CI mounts this reference read-only during the proof build.

```sh
./src/dev.sh prove Release linux-x64
./src/dev.sh test Release linux-x64
./src/dev.sh package Release linux-x64
(cd _package && sha256sum --check SHA256SUMS)
./scripts/check-runner-workflows.sh > workflows.jsonl
```

Release uses Bazel's `opt` mode and enables Rattle's full `-O3` passes on the proved runner. Debug keeps the development optimization budget. An optimizer failure stops the build. Full-suite pull requests include a [same-source comparison](runner-rattle-benchmarks.md#isolating-compiler-optimization).

For a quick local experiment, use [the isolated job benchmark](runner-rattle-benchmarks.md#fast-local-feedback). It runs synthetic jobs from a test-only layout. The development objects have no proof verdict. Use the verified package for release measurements and deployments.

Local and CI builds produce the same three files in `_package`. The release archive is `actions-runner-linux-x64-VERSION.tar.gz`. The compiler lists the assumptions for this build in `runner.verdict.axioms`. The `SHA256SUMS` manifest covers both files. Verify it before extracting the archive. For a development layout in `_layout`, use `src/dev.sh layout Release linux-x64`.

The [archive builder](../src/Runner.Rattle/package_archive.sh) reports available bytes and inodes on both the staging and output filesystems. On failure it preserves the original error, reports each program’s exit status and samples both filesystems again. CI also records space after proof verification, before the package build.

The workflow checks require network access for pinned action archives. For a separate directory containing the package and checksum manifest, set `RUNNER_PACKAGE_DIR`. The checks use the Node executable from that package. See [how to review a fixture change](runner-compatibility.md#review-the-workflow-checks).

### What the proof covers

[The production build](../src/Runner.Rattle/BUILD.bazel) checks the runner and its tests. The [inventory](../src/Runner.Rattle/tests/proof_inventory.py) accounts for every Rattle source, checks the module list against the filesystem and lists the callers of each verified decision. Run `python3 src/Runner.Rattle/tests/proof_inventory.py` to inspect the mapping. The last line reports the current number of runtime modules, total libraries, decisions, named postconditions, deliberate regressions and foreign imports. The CI job prints these totals for the exact commit it builds.

The [source map](../src/Runner.Rattle/tests/proof_sources.py) identifies the pinned C# methods and wire constants, and marks additional Linux policy. CI verifies the cited code at the original commit, including the exact task and template tags and Run Service routes. The source map is a review aid. A maintainer still needs to check that each specification represents the C# behavior.

The same `prove` command builds the [GitHub protocol contracts](runner-github-protocol.md), verifies their original sources and runs their negative controls. These proof libraries are separate from the shipped executable. The [production links](../src/Runner.Rattle/github_protocol/production.tsv) identify which contracts exercise actual runner functions. CI runs `check.py --require-production-coverage` against the binary's direct policy dependencies. Each public policy function must have a recorded call in the protocol proofs. Adding an unlinked function, removing a linked one, or changing the supported single-source library layout fails the check. The guard checks which functions the proofs call. It cannot establish that every production caller uses the right arguments or that every external service behaves as modeled.

Both mutation suites use [up to twelve batches](../src/Runner.Rattle/tests/proof_batches.py). Each numbered Bazel package keeps the same library across batches, so later cases replace its intermediate files. Each batch gets a new source directory and must independently fail every selected proof on the expected obligation. Missing or unrelated failures stop the run.

Every runtime module must call a verified decision in production code. Write the full library and function name, as in [the HTTP decoder](../src/Runner.Rattle/src/http.rt) calling `policy::http_status(a, b, c)`. The inventory checks the whole path and ignores imports, comments, string literals and test functions. This catches a disconnected library even when another module has a function with the same name. Review each caller for reachability and correct use of the result. Those checks are outside the source inventory.

The runtime uses Rattle's Rust dialect for I/O and orchestration. Its safety checks allow checked runtime failures, including panics. The libraries below use plain `#![total]` Rattle. Their contracts specify the actual results of the computations, with explicit invariants for loops.

| Library | Verified decisions |
| --- | --- |
| [Process and request boundaries](../src/Runner.Rattle/boundary/src/lib.rt) | Appending exactly one NUL-terminated argument or leaving the buffer unchanged, environment keys, HTTP control bytes, exact loopback names and IPv4 addresses, decimal ports, 64-bit JIT IDs and boolean strings |
| [Policy](../src/Runner.Rattle/policy/src/lib.rt) | HTTP status decoding, successful response range, alternate authentication, timeouts, parallelism, hosted job and deprecated version exits, process termination eligibility |
| [Archives](../src/Runner.Rattle/archive_rules/src/lib.rt) | Action lookup grouping, the batch switch, operation and result names, credential precedence, codeload authentication, resolution and download retry decisions, delay bounds, archive member types, relative link depth inside an action repository, parent path components and expanded byte limits |
| [Workflow syntax](../src/Runner.Rattle/syntax_rules/src/lib.rt) | Hex digits, UTF-16 escapes, expression whitespace, numeric tokens, identifier bytes, literal and function names, index argument evaluation, member access, collection identity, `fromJSON` property keys, `toJSON` line escapes, expression length, nesting depth, function lookup and arity, lazy arguments, format slots and memory limits, protocol token tags, sequence expansion, mapping insertion, duplicate keys and GitHub context exports |
| [Listener and reporting](../src/Runner.Rattle/wire_rules/src/lib.rt) | Delivery and worker message types, control messages and shutdown, typed broker errors, registration label types, UTF-16 label limits, credential-specific challenges, token response eligibility, configuration refresh envelopes and empty values, retry intervals and session recovery, camel-case task results, job telemetry field names and enum encoding, orchestration ID selection for renewals, Results status and conclusion codes, independent rotation of complete Results and timeline log rows |
| [VSS exceptions](../src/Runner.Rattle/exception_rules/src/lib.rt) | Shared mapping priority, identification of ten SDK types, the VSS response filter, canonical keys, session expiration and terminal action errors. |
| [Job endpoints](../src/Runner.Rattle/endpoint_rules/src/lib.rt) | Matching the system connection by name, requiring one match and checking its OAuth scheme and token. Results reporting requires the job variable and access token |
| [Run Service](../src/Runner.Rattle/service_rules/src/lib.rt) | Relative path resolution, acquisition protocol, operation-specific endpoint and token pairing, typed success responses and errors, retry budgets, initial dispatch and renewal deadlines |
| [Retry timing](../src/Runner.Rattle/backoff_rules/src/lib.rt) | SDK retry and timeout overrides, OAuth retry budget, transient statuses and transport errors, host shutdown veto, backoff bounds, lease startup and acquisition throttling |
| [Identity and OAuth](../src/Runner.Rattle/identity_rules/src/lib.rt) | Runner group selection, replacement authorization, pool ID limits, environment assignments, imported credential selection, first-renewal name changes, migrated broker retry and fallback, accepted flag spellings and selection of RS256 or PS256 |
| [Registration host](../src/Runner.Rattle/hosted_rules/src/lib.rt) | GitHub, pipelines and broker host matching, with explicit registration settings taking priority |
| [Workspace and container resources](../src/Runner.Rattle/resource_rules/src/lib.rt) | Cleanup selection, direct untracked directory removal, safe checkout path components, aliases, container selection, port fields and service health |
| [Container registry](../src/Runner.Rattle/registry_rules/src/lib.rt) | Exact GitHub registry destinations and use of hosted credentials only when both explicit fields are empty |
| [Child processes](../src/Runner.Rattle/child_rules/src/lib.rt) | PATH selection and prefix handling on Linux, step and worker deadlines, process tracking and duplicate environment entries, plus runtime, cache, Results and OIDC credentials for scripts, Node actions and Docker actions |
| [Workflow files](../src/Runner.Rattle/file_rules/src/lib.rt) | Failure status after processing command files, including preservation of an earlier nonzero exit |
| [Step and job outcomes](../src/Runner.Rattle/outcome_rules/src/lib.rt) | Implicit success conditions, job and composite status functions, original outcome, conclusion after `continue-on-error`, report status, cancellation, missing worker reports, fixed diagnostics for preflight errors, masked outputs and independent errors during finalization |
| [Protocol fields](../src/Runner.Rattle/record_rules/src/lib.rt) | GUID format, fixed-width hex, UTF-16 artifact sort keys, URI schemes, OCI digest widths, printable fields, annotation paths and ranges, empty-field fallbacks, step publication, issue limits and elapsed seconds |
| [Workflow commands](../src/Runner.Rattle/command_rules/src/lib.rt) | Command dispatch, echo suppression, first use and name validation of output commands, display-name selection, LF and CRLF boundaries, escape decoding, summary size limits, whole and trimmed secret selection, UTF-16 fragment thresholds, overlapping and zero-width mask ranges |
| [Action manifests](../src/Runner.Rattle/manifest_rules/src/lib.rt) | Composite reference parsing, workflow-origin selection, repository file selection, exact root and `runs` keys, handler-specific fields, input fields and warnings, output properties, expression contexts, Docker environment precedence, core keyword spellings, special float names, radix digits, explicit scalar tags, exponent thresholds, the first key in a sequence mapping and action handler selection |
| [Step execution](../src/Runner.Rattle/workflow_rules/src/lib.rt) | Command input names and flags, tool cache precedence, runner context field order, debug switch names, mask hint types and limits, blocking Node startup options, preserving runner-owned variables, Boolean data members, named and numeric step types (including quoted numbers), run defaults, shell labels and arguments, Node selection and job hook interpreters |
| [Container options](../src/Runner.Rattle/container_rules/src/lib.rt) | Linux cgroup and Docker API checks, host mount paths, byte-exact directory boundaries, job and action mount order, conflicting volume destinations, environment names, absolute script paths, volume forms, hook replies, state updates and service aliases |
| [Problem matchers](../src/Runner.Rattle/matcher_rules/src/lib.rt) | Coordinate bounds, handler order, separate stdout and stderr state, resets after skipped lines and completed matches, and repeated final patterns |
| [Live output and Node](../src/Runner.Rattle/stream_rules/src/lib.rt) | Stream tags, the 32 MiB line limit, framing of unfinished tails, partial reads, queue admission, batching, UTF-16 clipping and argument boundaries for the Node helper |

The [negative controls](../src/Runner.Rattle/tests/proof_negative.py) use a separate Bazel package path outside the source tree. Each copy of a total library has one deliberate regression. Keep `TMPDIR` outside `src/Runner.Rattle` so the production inventory remains exhaustive during these checks. Every named postcondition needs at least one case that targets it. A single edit can violate several guarantees, so the inventory rejects cases that generate identical source, even when they name different goals.

The checker rejects a case that also breaks a loop invariant. For example, to test how a scanner handles the end of a line, change the offset it returns and leave the scan intact. When the compiler names a clause, that name must match the target. A quoted expression can identify an unnamed return goal only if the expression occurs in the target clause. This distinction matters because a successful step and a continued failure can have the same conclusion. The [inventory tests](../src/Runner.Rattle/tests/test_proof_inventory.py) cover both cases.

The compiler checks the program's intermediate representation under [18 explicit foreign assumptions](../src/Runner.Rattle/foreign-contracts.txt). Packaging compares the emitted assumptions byte for byte with that file and stops on drift. The inventory allows one foreign block at the start of [linux.rt](../src/Runner.Rattle/src/linux.rt) and checks each assumption against the name of its C symbol. It rejects extra foreign declarations and unsafe code throughout the runtime, including test bodies.

The [signature check](../src/Runner.Rattle/tests/native_signatures.py) projects each reviewed declaration onto the Linux x64 C calling convention and asks the C compiler to check its function pointer type against [linux.h](../src/Runner.Rattle/linux.h). A borrowed slice contributes a pointer and an element count. For HTTP bytes the count is in bytes. For the wait set it counts 32-bit file descriptors. Read-only slices require a pointer to const data. This check cannot detect an exchange of parameters with identical types.

[Native tests](../src/Runner.Rattle/tests/linux_test.c) call every imported C function under AddressSanitizer and UndefinedBehaviorSanitizer, including child shutdown, restart and loopback HTTP. A second build runs with GCC coverage enabled. The [coverage check](../src/Runner.Rattle/tests/native_coverage.py) requires a positive execution count for each reviewed import in the direct tests before counting any fault injection. It checks function entry only.

For SDK requests the [HTTP adapter](../src/Runner.Rattle/src/http.rt) validates the method, URL and headers before calling the [native transport](../src/Runner.Rattle/http_process.c). It can use the [host's libcurl](start/envlinux.md) without starting a new process for each request. Each attempt has fresh handles and a bounded response file. Redirects stay disabled. Only the SDK retry policy may repeat an exchange. A failed attempt never switches transports mid-request. Archive and update downloads still use the curl executable and their own redirect rules.

The [HTTP fault tests](../src/Runner.Rattle/tests/http_fault_test.c) limit available file descriptors, interrupt reads and writes, and force child startup and exit failures. A local stand-in for curl checks the configuration and request body on separate descriptors. Each exchange must leave no child or open response file behind.

The [shutdown tests](../src/Runner.Rattle/tests/stop_test.c) check signal order and elapsed time even if the clock or sleep call fails. The [process tests](../src/Runner.Rattle/tests/forced_stop_test.c) exercise actual descendants. The [process fault tests](../src/Runner.Rattle/tests/process_fault_test.c) force startup failures and simulate a process that exits or changes sessions during cleanup. They intercept signals and check that the runner closes each process handle and verifies ownership before signaling. The final line coverage report includes all five test programs.

Changes to the Linux boundary require review of both the C implementation and its Rattle declarations. The release includes `runner.verdict.axioms` alongside the archive.

The theorem depends on these assumptions. The compiler and its code generator, linker, libc, Linux kernel, C routines, host curl and libcurl, interpreter processes and action code remain trusted. The proofs do not establish protocol equivalence, safe behavior of arbitrary workflows or correctness of the final machine code. Sanitizers, coverage checks and packaged workflow tests exercise the implementation outside that proof.

## Run the native package

Keep both `bin/Runner.Listener` and `bin/Runner.Worker` in the installation. They contain identical executable bytes. The listener launches the second path so a supervisor inspecting `/proc/<pid>/exe` can identify the job process independently. Replacing the worker with a symlink loses this distinction. The listener rejects a missing, symlinked or mismatched worker before launching the job, and the updater checks the pair before activation.

The comparison reads each executable in 32 KiB blocks and checks for EOF at the expected length. Its two buffers occupy 64 KiB regardless of the package size. The listener releases its decoded workflow context after workspace admission, before starting the worker.

`./config.sh --version` reports the runner compatibility version. `./run.sh --commit` identifies the source revision. CI supplies the checked-out commit to BuildKit. Local builds use the current Git revision, which does not include uncommitted edits. When building an exported tree, set `RUNNER_SOURCE_COMMIT` to its full Git hash or the command reports `unknown`.

Provisioners can run `bin/Runner.Listener warmup` to read the native binary into the Linux page cache. `./run.sh --startuptype service` accepts the service startup hint and uses the same signal handling as a manual run.

Extract the release archive into its own directory on a host that meets the [Linux prerequisites](start/envlinux.md). The packaged commands store credentials and settings in a private `.runner-rattle` directory beside the wrappers. Configure with `--disableupdate` for manual updates. A listener with updates enabled accepts a newer Rattle package offered by its configured service when the archive matches the service checksum. It activates the release through `.runner-current` and restarts the listener after closing its session.

```sh
./config.sh --unattended --url https://github.com/OWNER/REPO --name linux-rattle --disableupdate
./run.sh --once
./config.sh remove
```

Set `ACTIONS_RUNNER_INPUT_TOKEN` to a registration token for configure and a removal token for remove. You can also pass the token with `--token`.

Use `--runnergroup NAME` to select a self-hosted group when the server offers one. Both registration flows look up the configured runner name before creating local keys. If the name already exists, configuration stops unless you supply `--replace`. Only replace a runner you control after draining it. See [group and replacement selection](runner-compatibility.md#registration-and-replacement) for the rules.

The listener consumes `ACTIONS_RUNNER_INPUT_` variables before launching helpers or jobs. It matches names without regard to ASCII case, trims values and removes blank and unknown inputs too. Command-line options take priority. Use `ACTIONS_RUNNER_INPUT_ONCE=true` for one job. The [upstream parser](https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Listener/CommandSettings.cs#L448-L461) accepts Boolean flags such as `true` and `false`. A numeric `1` does not enable a command flag.

The HTTP client requires HTTPS outside loopback. For local tests, plain HTTP accepts `localhost` without regard to ASCII case, canonical dotted IPv4 addresses in `127.0.0.0/8`, `[::1]` and `[0:0:0:0:0:0:0:1]`. Plain HTTP bypasses network proxies.

Use `./config.sh --check --url https://github.com/OWNER/REPO` to check connectivity from the runner host. [Network troubleshooting](checks/network.md)

For just-in-time startup, pass the encoded configuration with `./run.sh --jitconfig CONFIG` or set `ACTIONS_RUNNER_INPUT_JITCONFIG` for `./run.sh`. The environment variable keeps the value out of the listener argument list.

On a fresh installation with both `Ephemeral` and `DisableUpdate` set, the listener imports the key and settings into a private directory for that run. The initial writes keep their permissions and error checks, and the settings file is still renamed into place. The listener skips the two file syncs for this disposable copy. It removes the directory on normal exit. A hard kill can leave private files behind, but the next run always uses a new directory.

Passing `--once` alone leaves the syncs in place. Persistent JIT imports, `migrate`, registration changes and later agent name updates keep their existing file syncs.

The importer accepts an unsigned 64-bit `AgentId` and a nonnegative `PoolId` up to 2,147,483,647. An out-of-range pool ID fails before registration contacts the broker.

For the usual eight-field, 2,048-bit RSA parameters with exponent 65537, the [importer](../src/Runner.Rattle/src/jit.rt) decodes the envelope and translates the supplied unsigned fields to DER in Rattle. The host's `/usr/bin/openssl pkey` imports the key and writes PKCS#8 PEM. This avoids starting Node on the usual JIT and mounted-file paths. Other key sizes, extra fields and ambiguous spellings still use the bundled Node JWK importer. Keep Node installed for those configurations and JavaScript actions. Both paths pass filenames to the importer and remove their private scratch data. The broker and OAuth requests are unchanged.

The importer accepts the original OAuth credentials and optional `.credentials_migrated` and `.runner_migrated` files. It selects the alternate credential only for the exact scheme `OAuth`. Invalid credential JSON stops startup. The original OAuth record controls whether the broker can try `authorizationUrlV2` on the selected credential. The presence of `enableAuthMigrationByDefault` enables it even when the value is the string `"false"`.

A usable `.runner_migrated` with `UseV2Flow` starts a broker session first. The primary settings determine one-job mode. A non-hosted runner can return to its primary target if the trial fails before establishing a session. A successful session, shutdown or a hosted target prevents replay. Check for an existing listener before restarting a conflicted identity. The migrated trial uses separate budgets of three ordinary failures and eight counted conflicts with 30 seconds between attempts. The listener [refreshes the active credential once](runner-compatibility.md#listener-retry-behavior) on an initial HTTP 401 or 407. During authentication migration a failed session can defer the alternate audience for one hour. The first conflict at that point does not count toward the conflict budget. Once migration is disabled or deferred, an invalid client or a final HTTP 401 or 403 stops that trial. A primary session retries other server failures every 30 seconds until shutdown and applies the same conflict budget. Token errors and transport errors before a primary HTTP response can still stop startup. Full SDK exception classification and secondary credential verification remain open.

For an ephemeral worker with updates disabled, you can mount `.runner`, `.credentials` and `.credentials_rsaparams` read-only in the installation directory. Start `./bin/Runner.Listener run` there without any JIT argument. The listener locks `.runner`, imports into a private temporary directory under `/tmp` and removes that directory when the listener returns. It leaves all original files in place. Both targets must be ephemeral with updates disabled. The controller must dispose of them with the worker. Keep `/tmp` and the configured work folder writable. Existing Rattle state takes precedence over mounted files. Persistent and updatable installations use [migration](#move-an-existing-runner).

On a systemd host, configure the runner as the account that will run it. The installation path may contain spaces. Avoid a trailing space, control characters, double quotes, backslashes, `$` and `%`. Install and start the service from the extracted package as administrator.

```sh
sudo ./svc.sh install RUNNER_USER
sudo ./svc.sh start
sudo ./svc.sh status
```

Stop and uninstall the service with `sudo ./svc.sh stop` and `sudo ./svc.sh uninstall` before removing the runner configuration.

## Move an existing runner

1. Drain the original Linux x64 runner, stop its listener and service, and retain the original installation and service configuration for rollback. Two listeners must never share an active identity.
2. Verify the archive checksum, extract into a separate private directory and check `./config.sh --version`. Confirm `.runner-package` contains `rattle-linux-x64`. The conventional archive name alone does not distinguish the implementations.
3. As the service user, copy `.runner`, `.credentials` and `.credentials_rsaparams` with owner-only permissions. Preserve `.runner_migrated` and `.credentials_migrated` if present. Include `.env` and `.path` if needed. The importer treats `.env` as literal assignments. `NAME=` removes an inherited variable when the listener starts. Spaces and additional equals signs in nonempty values are preserved. The `.path` snapshot applies to service launches and an explicit `PATH` in `.env` takes precedence.
4. Run `./config.sh migrate`. Check access to the work directory, certificates, Docker socket and hook paths. Keep the imported credentials and the original files out of workspaces, logs and backups with broad access.
5. Start `./run.sh --once` for an isolated trusted job before switching over the service. Compare checkout, artifacts, logs, cancellation and cleanup for your workflows. A migrated configuration keeps the original update setting. GitHub's upstream packages cannot update a Rattle installation. Prefer a separate registration with `--disableupdate` for a pilot.

For rollback, drain and stop the new service, then restart the original installation with its original files. Avoid `config.sh remove` on a migrated identity during rollback because that removes its server registration. An ephemeral runner that has consumed a job needs a fresh registration.

## Docker service startup

[Container selection](../src/Runner.Rattle/src/container_resources.rt) runs before Docker or the container hooks. The worker removes a single lowercase `docker://` prefix. An empty image disables that service or leaves the job without a container. A declaration missing its image fails setup. Setting `ACTIONS_RUNNER_REQUIRE_JOB_CONTAINER=true` also rejects jobs that have no active job container.

A service can specify `command` or `entrypoint` when the job variable `actions_service_container_command` parses as true or the runner environment switch `ACTIONS_SERVICE_CONTAINER_COMMAND` is enabled. For both runner switches, the worker accepts `1`, `true` and `$true` ignoring ASCII case. The job variable accepts a Boolean string with optional surrounding whitespace. The [template converter](https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Sdk/DTPipelines/Pipelines/ObjectTemplating/PipelineTemplateConverter.cs#L248-L376) rejects those keys on a job container even if the values are empty. The hook adapter also applies the permission check to `entryPointArgs`.

Before creating a network for direct job or service containers, the [worker](../src/Runner.Rattle/src/job_containers.rt) rejects an init cgroup containing `:/docker/` ignoring ASCII case. It requires a Docker server API of at least 1.35. Plain jobs, standalone Docker actions and hook-managed containers skip this check.

The [pinned Docker client](https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Worker/Container/DockerCommandManager.cs#L55-L88) requires both version commands to succeed and uses the first nonempty server stdout line for both comparisons. A missing server line stops the probe before the client command. Client version text is informational. The worker accepts Docker's ASCII `major.minor[.patch]` format embedded in the line and checks every matched component against the signed 32-bit maximum. The [policy proofs](../src/Runner.Rattle/container_rules/src/lib.rt) cover the marker, decimal accumulation and minimum version. The [protocol fixture](../src/Runner.Rattle/tests/protocol_smoke.py) checks the command order and separates stdout from diagnostics.

For job and service containers, Docker receives one `-p` argument per distinct [port declaration](../src/Runner.Rattle/src/container_resources.rt). The `prepare_job` hook receives the same list in `portMappings`. The first occurrence fixes the position. `8080` and `8080/tcp` remain separate strings. Both paths reject empty declarations and strings containing NUL, CR or LF.

The worker reads each service's published ports immediately after starting the container. It adds the container ID, ports and job network to `job.services` in that order. Docker reports one line per binding. A row such as `5432/tcp -> [::]:32768` makes `job.services.db.ports['5432']` equal to the string `32768` for a service named `db`. If multiple rows publish the same target port, its first position is preserved and the last host port wins. The [port parser](../src/Runner.Rattle/resource_rules/src/lib.rt) assumes Docker's ASCII decimal ports and protocol names.

After starting all services, the worker inspects each one in order. A missing running row in `docker ps` produces a setup warning. An empty first health response means the image has no health check. Once Docker reports `starting`, the worker [waits between probes](../src/Runner.Rattle/backoff_rules/src/lib.rt) from two seconds up to 32 seconds and accepts only `healthy`. Cancellation interrupts the wait. Ordinary negative results are collected across services before setup fails. The worker keeps raw Docker diagnostics out of workflow logs because containers can print credentials.

See the pinned [service lifecycle](https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Worker/ContainerOperationProvider.cs#L93-L140) and [health loop](https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Worker/ContainerOperationProvider.cs#L432-L451). These checks apply to the direct Docker path. A container hook owns the lifecycle when configured.

## Job container paths

For a checkout such as `_work/demo/demo`, a script in a job container starts in `/__w/demo/demo`. Docker and the `prepare_job` hook use the same [mount list](../src/Runner.Rattle/src/job_paths.rt). A service by itself leaves the script on the host.

| Host directory | Job path | Access |
| --- | --- | --- |
| Current checkout under the work root | `/__w/<checkout path>` | Read and write |
| Private job scratch directory | `/__w/_temp` | Read and write |
| Scratch subdirectories `_github_home` and `_github_workflow` | `/github/home` and `/github/workflow` | Read and write |
| Default tool cache under the work root | `/__w/_tool` | Read and write |
| Tool cache outside the work root | `/__t` | Read and write |
| Packaged `node24` and `node24_alpine` directories when present | `/__e/node24` and `/__e/node24_alpine` | Read only |

A path can name a directory without granting access to its host contents. For example, `RUNNER_WORKSPACE=/__w/demo` describes the parent of the checkout. The system mounts leave sibling checkouts, the work root, job request and report, Docker login files and the Docker socket outside the container. The [Docker test](../scripts/check-runner-containers.py) checks that a host marker stays hidden and that outputs, artifact declarations and cache writes reach the host.

Each path must equal a mapped directory or start with that directory followed by a slash. The home and workflow directories take precedence over the temporary directory. A tool cache under the work root follows the work mapping. The worker translates a script's working directory and environment independently of the [action input setting](runner-compatibility.md#paths-in-action-inputs). The command files stay under `/__w/_temp/_runner_file_commands`. Their host-side readers use the private job directory.

Use `container.volumes` for extra mounts. The job wrapper rejects mount switches in `container.options` and volumes that overlap a system mount. It also rejects relative destinations, empty path components and dot segments. Review any additional host access a workflow requests before enabling direct Docker.

## Container action paths

For registry and Dockerfile actions, both the [Docker CLI wrapper](../src/Runner.Rattle/src/container_action.rt) and `run_container_step` apply the [upstream mount order](https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Worker/Handlers/ContainerActionHandler.cs#L181-L204). Later rows take precedence when directories overlap.

| Host directory | Action directory |
| --- | --- |
| `$RUNNER_TEMP` | `/github/runner_temp` |
| `$RUNNER_TEMP/_github_home` | `/github/home` |
| `$RUNNER_TEMP/_github_workflow` | `/github/workflow` |
| `$RUNNER_TEMP/_runner_file_commands` | `/github/file_commands` |
| `$GITHUB_WORKSPACE` | `/github/workspace` |

The worker translates environment values that equal a host directory or start with that directory and a slash. Linux matching compares bytes. Action arguments remain unchanged. `HOME` and `GITHUB_WORKSPACE` use their action paths. Runner-generated file paths can appear on the Docker command line. The wrapper forwards other action environment values by name. It leaves the host Docker socket unmounted.

The file command reader opens each command directory without following symlinks and uses its descriptor for file access. These mounts do not grant extra host paths to artifact declarations.

The live feed and archive replay the same command rules. Echo uses the setting in effect as each command arrives. `::echo::on` cannot expose a raw debug or annotation command. Debugging prefixes every decoded line, including empty lines. Mask commands can echo only a fixed marker. A valid pause or resume writes a masked copy of its input independently of echo. The Linux worker rejects invalid pause tokens and masks long tokens in their encoded and resumed spellings.

Workflow commands such as `::warning file=…` describe files that may be missing. The [command parser](../src/Runner.Rattle/src/action_commands.rt) translates an action container's path using its own mounts. Other steps use the job container's paths when available. For a file inside the checkout the worker reports the workspace-relative spelling. A path equal to the workspace keeps its translated name. This is a lexical operation and opens no files. Masking covers the supplied path, its translated spelling and the fields sent with the issue.

## Container hooks

Set `ACTIONS_RUNNER_CONTAINER_HOOKS` to an absolute path ending in `.js`, `.sh` or `.ps1`. Install the hook on the host under operator control. When the job enables `DistributedTask.AllowRunnerContainerHooks`, the [worker](../src/Runner.Rattle/src/container_hooks.rt) writes a single UTF-8 JSON line to standard input and closes it. A shell hook can read it with `IFS= read -r request`. The line feed counts toward the 16 MiB limit. JavaScript uses the bundled Node runtime. Shell hooks prefer Bash and fall back to sh. PowerShell hooks require pwsh or powershell on the host.

Write a JSON object to the supplied `responseFile` for `prepare_job`, including for a services-only job. Supply `isAlpine` for a job container. The worker saves an object-valued `state` for later commands. Omitting it or setting it to null preserves the last state. A valid setup state reaches cleanup even if a service cannot be published.

In [the upstream response format](https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Worker/Container/ContainerHooks/HookResponse.cs#L7-L35), `context.services` is an ordered array. Return rows in request order with a `ports` object on each row, using `{}` for no ports. The worker publishes each service's ID, network and ports under the corresponding request alias. Only ID and network are copied to `job.container`. Additional reply fields stay out of the expression context.

## Action preparation and job telemetry

[Action preparation](../src/Runner.Rattle/src/action_source.rt) groups the job's repository steps before the first workflow command runs. Distinct `owner/repository@ref` keys share a resolution request. Paths on the same revision use the first path for resolution and the same extracted directory for execution. The worker checks the directory's device and inode again before use. It prepares composite children when it loads their manifest. This can differ from the [original traversal](https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Worker/ActionManager.cs) for nested and skipped composites.

The [manifest reader](../src/Runner.Rattle/src/action_manifest.rt) uses the same handler selection for YAML and JSON. Write `runs`, `using`, `main` and the other declared keys in their exact casing. The value of `using` ignores case, so `NoDe24` selects Node. Root metadata such as `branding` may be present, but `RUNS` cannot supply `runs`. Duplicate root keys fail even when only their casing differs.

Each field in `runs` must belong to the same handler in the [pinned action schema](https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Worker/action_yaml.json). For example, a Node action with `main` and `image` fails before its entrypoint runs. The parser can report the first error sooner than the original reader, which accumulates template errors. Built-in plugin execution remains unsupported.

The reader checks every [embedded step](https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Worker/action_yaml.json#L121-L156) before the first child runs. For a script, supply both `run` and `shell`. You can also set `working-directory`. For an action, supply `uses` and put its inputs in `with`. Even `with: {}` conflicts with `run`. The distinction is whether the key is present, so an explicit empty `shell` still satisfies the script schema and uses the default shell at execution.

To include child markers in composite action logs, set the job variable `actions_runner_emit_composite_markers` or the runner environment variable `ACTIONS_RUNNER_EMIT_COMPOSITE_MARKERS` to `true`. The [embedded step handler](../src/Runner.Rattle/src/composite_steps.rt) writes `start-action` and `end-action` on the parent task. It reserves all explicit IDs before naming other steps, escapes marker properties, and limits displays to the first line and 1,000 UTF-16 units. It masks values before truncation and masks the completed line again. The end marker distinguishes a continued failure from a successful command. Skips report zero milliseconds.

An error evaluating a later child's environment stops the composite before that child starts. An error evaluating the output mapping discards the entire mapping. In both cases the parent task retains prior child logs and the context for registered cleanup steps.

The [input schema](https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Worker/action_yaml.json#L17-L30) allows extra metadata. Use the exact key `default` for expressions. It accepts `github`, `strategy`, `matrix`, `job`, `runner` and `hashFiles`. The reader checks the expression even when the caller supplies the input. It evaluates a default only for a missing input. A case variant such as `Default` can supply a literal. Quote a `deprecationMessage` that would otherwise parse as a number or a Boolean.

The worker preserves supplied names and order. It issues a masked deprecation warning only for an exact name match, then appends missing defaults in declaration order. After successful evaluation, it checks for unexpected names without regard to ASCII case and reports them together. A warning leaves the inputs available to the action. Docker actions also accept `entryPoint` and `args`.

Each [output definition](https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Worker/action_yaml.json#L163-L175) accepts the exact keys `description` and `value`. Both are optional. A composite publishes an explicit empty value and skips an output that has no `value` key. The reader checks output metadata even for Node and Docker actions. A description is literal. A value can use `github`, `strategy`, `matrix`, `steps`, `inputs`, `job`, `runner` and `env`. The reader checks the full expression, including unused branches, before running an action.

Docker action `runs.env` expressions have access to `inputs`. The reader checks duplicate names before expansion and the worker checks them again after expansion, ignoring case in both passes. The worker evaluates the mapping before applying changes. An existing Linux variable wins only with the same spelling. For example, a supplied `MODE` takes precedence over a manifest `MODE` but can coexist with a manifest `mode`. The worker also enforces its environment name restrictions for both Docker and container hooks.

Either the job variable `actions_batch_action_resolution` or the operator switch `ACTIONS_BATCH_ACTION_RESOLUTION` enables reuse of already prepared keys across groups. A group containing only local references needs no HTTP request. The legacy resolver still records a successful empty resolution for that group. A missing key fails preparation before a download event is recorded. Rattle rejects download information on unsuccessful HTTP responses, including those the original Launch V1 reader might deserialize.

When action preparation fails, the [worker](../src/Runner.Rattle/src/worker.rt) marks eligible errors as infrastructure issues. The Run Service completion carries the first category from a retained annotation. The possible values are `resolve_action`, `error_download_action` and `invalid_action_download`. Only the [preparation rules](../src/Runner.Rattle/archive_rules/src/lib.rt) supply these values. Workflow commands cannot set them. A masked diagnostic remains on the owning record.

A composite child can defer an issue to its job or its nearest task. `RunService.FixEmbeddedIssues` selects the task. Without it, `actions_send_job_level_annotations` controls publication on the job. Each record keeps the first ten errors, ten warnings and ten notices. The [reporter](../src/Runner.Rattle/src/step_report.rt) processes direct issues before deferred ones. The cap applies to reported issues and leaves log delivery independent.

The [worker](../src/Runner.Rattle/src/action_commands.rt) records a fixed notice on the first `set-output` and `save-state` command in a job, even when the warning setting is off or the name is missing. Action resolution and download events contain only an operation and a result from a closed list. The worker applies the final job masks before serializing messages. The Run Service `telemetry` field is absent when empty. A legacy worker completion event on plan version 8 or later carries `jobTelemetry` even when empty, with no type field on general events. Listener-generated failures have no worker telemetry.

[Legacy step telemetry](../src/Runner.Rattle/src/step_report.rt) is a separate `actionsStepsTelemetry` list in the worker event for those plans. Each completed handler with a type contributes one row. A top-level row can include a result, both UTC timestamps and elapsed seconds rounded up. An embedded action shares its enclosing step ID, carries its own type and context, and omits the enclosing result, timings and issues. A composite's lifecycle flags reflect the child handlers observed by this worker. It discovers child actions during execution, so a child skipped before dispatch can affect the flags differently from advance preparation in C#.

The worker reapplies the final masks to action, ref, context and issue text. It takes the first three nonempty warnings or errors and ends each message at a complete Unicode character within 256 UTF-16 code units. It omits raw Git diagnostics and hook paths. The [legacy fixture](../src/Runner.Rattle/tests/legacy_protocol_smoke.py) checks the separate setup, main, embedded, post and completion rows. Run Service receives individual `stepResults` fields independently of the legacy telemetry filter.

### Shell steps

Each `defaults.run` mapping replaces the previous mapping, including when the new one is empty. In a layer with multiple spellings of `run`, the worker evaluates only the first matching value. Composite children use their own step settings. An empty `shell` input falls back to the applicable default. An empty `workingDirectory` selects the workspace.

Linux preserves the supplied line endings. The implicit host shell prefers Bash and uses `-e`, with `sh` as the telemetry label. An explicit `shell: bash` also enables `pipefail`. Only the exact lowercase command names `pwsh` and `powershell` get the PowerShell error and exit handling wrapper.

## Workflow event files

The worker can reuse the indented JSON for a job’s immutable `github.event` when its allocated buffer fits in 1 MiB. It borrows text events as supplied and formats larger values on demand. The cache belongs to one job.

Each reached hook or action still prepares the private directory and replaces `event.json` before publishing the path. An earlier script can change the file, delete it or replace it with a symlink. The worker never treats the existing file as a trusted copy. The [event tests](../src/Runner.Rattle/tests/action_resolution_smoke.py) exercise replacement and failure paths. The [replay proof](../src/Runner.Rattle/github_protocol/event_replay/README.md) covers the order of writes given the payload identity. The identity of the cached bytes and the filesystem operations remain runtime assumptions.

## Step progress

On Run Service jobs the worker can send a successful foreground completion and the next foreground start in one [Results request](../src/Runner.Rattle/src/results.rt). The two records retain distinct task IDs, timestamps and timeline order. The worker sends the request before launching the next step. A cancellation during the send produces a separate canceled completion and prevents the script from starting.

Setup starts in its own request. A successful setup completion can share the first foreground start when no job-start hook intervened. The start must have a distinct ID, the ordinary `success()` condition, no step environment to evaluate and a display name available without running an expression. A skipped or canceled start flushes the setup record on its own. The worker sends individual updates for legacy jobs, background work, cleanup, non-successful steps and successors that need dynamic preparation. It does not wait for a timer to fill a batch.

Both records share one acknowledgement. If the reply is lost, the [HTTP client](../src/Runner.Rattle/src/http.rt) can retry the same request with the same `change_order` and `X-Is-Retry: 1`. The receiver can see that pair twice. A successful retry keeps pairing enabled. After a terminal failure, the receiver might miss both records. The worker keeps final step results, never resends the failed pair as two new updates and sends later progress individually. Log and summary uploads also count toward the existing failure policy.

See the measurements for [adjacent steps](runner-rattle-benchmarks.md#fewer-progress-requests) and [setup](runner-rattle-benchmarks.md#setup-and-first-step) for the request counts and the [protocol contracts](runner-github-protocol.md) for the proof boundaries.

## Signed Results uploads

For a log page or step summary, the worker gets a signed storage URL and prepares the masked body before sending it. The [upload client](../src/Runner.Rattle/src/results.rt) clears curl’s automatic `Expect: 100-continue` header for these data PUTs. A storage service can read the data immediately even when it sends no interim response. A grant rejected early can cost some extra transmitted bytes. Storage requests still use the signed URL alone, without the Results bearer token.

The worker still waits for the final reply. A rejected step upload gets no metadata or completed line count. The combined job log has its own upload. The [packaged log checks](../scripts/check-runner-large-logs.py) exercise both sealing modes, a single block, masking and a storage rejection. See the [upload measurements](runner-rattle-benchmarks.md#large-log-uploads).

## Live console

The worker allows the packaged Node masking helper up to 15 seconds to open its local socket during job setup. A missing runtime, an early exit or a timeout fails setup before any workflow command starts. The worker sends the patterns only after connecting. Each read and write still has a two-second timeout. The optional Node console transport has a separate three-second startup budget.

For a Results feed, the worker starts the local Node helper on a private socket pair before sending the first setup progress update. It keeps the feed URL and credential in the worker until that request finishes and the helper signals readiness. A ready signal already in the socket wins even after a slow request. Otherwise the worker waits only for the remaining startup budget, measured from launch. An exit, invalid signal or timeout leaves the job and both archives running without live output. The [startup checks](../scripts/check-runner-live-logs.py) exercise all four cases. The [measurements](runner-rattle-benchmarks.md#results-console-startup) cover short ephemeral jobs.

The [console reader](../src/Runner.Rattle/src/live_console.rt) numbers lines per step, including empty or dropped lines. It reads stderr before stdout when both are ready in a drain round. It redacts output before clipping it to 1,024 UTF-16 code units and appending `...` if necessary. A split surrogate at that boundary becomes U+FFFD on the UTF-8 wire.

The [queue](https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Common/JobServerQueue.cs) admits up to 1,024 nonempty lines. Ordinary passes take up to 501 entries and group them by step in batches of up to 100. Shutdown retains at most the last two pending batches per step. The local reader also limits queued text to 32 MiB and stops previewing an unfinished line beyond 1 MiB. Scheduling, transport errors and these local limits can affect which lines arrive live. The worker reads the step journal separately for the archive.

Legacy jobs use the [job server feed](https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Common/JobServer.cs#L229-L295) even without a Results endpoint. A separate helper receives the job credential and masked batches on a private socket. It converts an initial lowercase `https://` or `http://` to the WebSocket scheme and leaves the rest of the URL unchanged. Plaintext connections are limited to loopback. The helper records a successful local socket write when the buffer drains. GitHub does not acknowledge individual frames.

For a short Results job, the worker can finish before the WebSocket opens. When the worker has ended its input and the helper has submitted the last queued message, the helper checks the socket's buffered byte count. If bytes are still pending, it checks once more on the next event loop turn. The regular 100 ms check and one-second shutdown timeout still apply. The [late handshake fixture](../scripts/check-runner-live-logs.py) holds the connection until the step log is archived, then checks the masked lines, close frame and both archives.

When the socket is absent or a write fails, the helper sends the whole batch over the authenticated VSS timeline feed. The route identifies the job record and the wrapper identifies the step. An interruption during a write can cause duplicate lines. The helper retires the socket when more than five batches have been attempted and the integer failure percentage exceeds 50. An initial connection failure leaves REST as the only transport. Results-only jobs use their own endpoint and never post to the legacy feed.

The worker limits a local send to 50 ms and waits up to five seconds for the helper at shutdown. These limits protect job execution when a network service stalls. Masked interruption checkpoints are written before the live queue can discard complete lines. A failure writing a checkpoint leaves the live path active, and a lost helper leaves checkpointing active within the recovery limits.

## Log uploads

The [pinned log writer](https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Common/Logging.cs#L73-L164) rotates after a full message reaches or crosses 2 MiB for Results or 8 MiB for the legacy timeline. It measures the UTF-8 bytes of the round-trip UTC timestamp, one space and the masked message. A single long message can exceed a threshold. Linux line terminators and file preambles do not count toward it.

The [Rattle uploader](../src/Runner.Rattle/src/results.rt) formats each captured line when publishing the archive. These timestamps can be later than the live output. Every page starts with the three-byte [UTF-8 preamble](https://github.com/dotnet/runtime/blob/v8.0.0/src/libraries/System.Private.CoreLib/src/System/Text/UTF8Encoding.cs#L54-L56). An exact cut at the end produces a final file containing only that preamble, as [StreamWriter flushes the encoding on an empty file](https://github.com/dotnet/runtime/blob/v8.0.0/src/libraries/System.Private.CoreLib/src/System/IO/StreamWriter.cs#L236-L264). Results receives the cumulative line count only after storage accepts every block. A fresh logger with no messages sends no file.

### Interrupted legacy jobs

When a job worker outlives the cancellation deadline, the listener waits for forced termination before attempting [log recovery](../src/Runner.Rattle/src/log_recovery.rt). The worker writes complete, masked lines to an unlinked file owned by the listener. The Linux implementation requires access to the parent file descriptor through `/proc`. Each job can retain up to 100,000 lines and 32 MiB including record IDs. The listener discards an interrupted final line and ignores the worker’s potentially incomplete job report.

Only declared steps already present in the returned job timeline qualify. The listener uses the job credential to append to an existing log or create a missing log, then publishes new references together. A recovery failure produces a fixed warning and leaves the dispatch result unchanged. Without a completed worker report, the listener sends neither a synthetic timeline result nor a worker completion event. Legacy plans below version 8 still require the dispatcher to finish the agent request. A regular worker exit uses the ordinary report. Run Service jobs skip this legacy path.

## Local job monitor

Leave the monitor unset unless the operator needs the upstream job notification protocol. Its `Start` message contains the job's access token in plaintext. Use only a trusted receiver running in an isolated network namespace with the listener. Keep the raw stream out of diagnostics.

Set `--monitorsocketaddress 127.0.0.1:PORT` at registration or supply `MonitorSocketAddress` in a trusted runner configuration. The listener opens the connection before polling, sends `Start` after launching a worker and sends `End` when the job finishes. Connection failures leave the job running. The listener accepts only numeric IPv4 loopback addresses and a nonzero port. Invalid or remote values in an imported configuration leave monitoring disabled.

## Host job hooks

The worker [resolves and installs actions before running either hook](runner-compatibility.md#administrator-hooks-and-event-files). If action preparation fails, neither hook runs. After successful preparation, even a failing start hook leaves the completion hook eligible. Keep the credentials needed to resolve private actions available during preparation. A start hook runs too late to supply them.

When a job supplies `system.workflowFileFullPath`, the worker also [validates the workflow input context](../src/Runner.Rattle/src/workflow_context.rt) after downloading actions and before admitting hooks. A malformed input context fails setup without running either hook. The error message contains no input values.

Set `ACTIONS_RUNNER_HOOK_JOB_STARTED` and `ACTIONS_RUNNER_HOOK_JOB_COMPLETED` to absolute paths to operator-provisioned Bash, PowerShell or JavaScript scripts. The worker runs them on the host before workflow steps and during job finalization. Both scripts receive the standard runner environment and file commands. JavaScript hooks and internal tools use the packaged Node 24 runtime. The runner accepts actions declaring `node12`, `node16`, `node20` or `node24` and executes them on Node 24, using the Alpine build in Alpine job containers. An older interpreter in the installation or a job-supplied `PATH` cannot override this selection.

When testing a mounted installation, check access as the service account. It needs search permission on every parent directory and read permission on the hook files. Keep operator-owned hooks and the Node launcher outside writable workspaces. Test a workflow step between the two hooks and verify that the registration files remain unchanged.

## Process cleanup

A step can override `CI` but a host child always receives `GITHUB_ACTIONS=true`. A missing `CI` defaults to `true`. The worker applies these rules when it starts a child. Expression evaluation still sees the supplied step environment.

The [step grace periods](../src/Runner.Rattle/child_rules/src/lib.rt) follow [ProcessInvoker](https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Sdk/ProcessInvoker.cs#L443-L464). Allow up to 7.5 seconds after SIGINT and 2.5 after SIGTERM. A failed send skips its wait. Interruptions during a wait consume time on the same monotonic clock.

The supervisor waits on a process handle (`pidfd`) and any open output sockets. A process exit or a readable stream can wake the coordinator immediately. The previous polling intervals still bound time between checks for cancellation, deadlines and pending work. If the kernel cannot supply a handle, stream events and the timer still work. The wait itself never reaps or signals a process.

A single-job listener can finish an idle cancellation poll when its worker exits. This needs a process handle, libcurl 7.80 or later, and a single TCP socket with unchanged receive counters since the GET began. Partial replies, extra TLS traffic and unavailable counters keep the original four-second deadline. Persistent listeners keep reading for control messages even after the worker exits.

The [Linux supervisor](../src/Runner.Rattle/process.c) checks for child exit before enforcing the step deadline. Untimed steps skip the deadline clock. An interrupted poll resumes normally. If the clock fails or the poll cannot sleep for another reason, the supervisor stops the process group, reaps the child and returns the original system error. The [step tests](../src/Runner.Rattle/tests/stop_test.c) inject those failures and check that a cleanup error cannot replace the original one.

Canceling the entire job uses a different deadline. For a matching job ID the listener reads the service timeout as a .NET `TimeSpan`, discards sub-millisecond ticks, takes at least 60 seconds and reserves 15 for [listener cleanup](https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Listener/JobDispatcher.cs#L1266-L1290). A missing or invalid value, including a duration outside unsigned 32-bit milliseconds, gives the worker 45 seconds. The listener sends SIGINT in place of the original IPC request and waits once before forceful cleanup. It starts this clock at signal delivery.

The [Linux supervisor](../src/Runner.Rattle/process.c) starts each job worker in a new session. Individual steps and cleanup commands can use separate process groups in that session. On a forced stop the supervisor holds the worker's identity until it has signaled the group and made up to two passes over the other session members. It opens a PID file descriptor and rechecks membership before signaling each one. A process that creates its own session can escape this sweep. [Clock tests](../src/Runner.Rattle/tests/stop_test.c) check the deadlines. A [live process test](../src/Runner.Rattle/tests/forced_stop_test.c) checks that an unrelated process survives and that the wider sweep runs only on a forced stop.

On normal exit the worker cleans up its own [adopted descendants](https://man7.org/linux/man-pages/man2/PR_SET_CHILD_SUBREAPER.2const.html) for up to two seconds. It uses the last exact `RUNNER_TRACKING_ID` entry and compares the value to the job's marker ignoring ASCII case. Clearing the marker opts a program out. Setting `process.clean` to `false` disables tracking. The [job variable parser](../src/Runner.Rattle/src/workflow_job.rt) trims surrounding whitespace and NUL characters and ignores case. An absent or unrecognized value keeps tracking enabled.

Cleanup is best effort. It requires a readable procfs, subreaper support and permission to use PID file descriptors. A program can remove its marker. Use a separate disposable worker for each untrusted job.

## Run local shell steps

```sh
_layout/run.sh --workspace /path/to/workspace --outputs /path/to/new-output-dir -- \
  setup.sh build.sh
```

Script paths resolve from the workspace. The optional `--outputs` path resolves from the working directory where you launched the runner. It must name a new directory. The runner writes `1.output`, `2.output`, and so on as steps execute. Pass UTF-8 paths and use UTF-8 for file commands.
