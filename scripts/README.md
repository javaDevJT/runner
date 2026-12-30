# Runner scripts

Run commands from the repository root on Linux x64.

## Verification

- [check-workflows.sh](check-workflows.sh) verifies the actionlint download and lints all workflow definitions.
- [Proof matrix](../docs/contribute.md#ci-and-releases) runs the negative controls on private BuildKit workers. Reproduce the first of four full-suite shards with `./src/dev.sh prove-negative Release linux-x64 0 4`. The index starts at zero. See [PR proof selection](../docs/contribute.md#pull-request-proof-selection) to preview a change. Use `./src/dev.sh prove Release` for all positive proofs and both complete mutation suites.
- [check-runner-workflows.sh](check-runner-workflows.sh) runs the Rattle package against the [loopback service](runner_fixture.py). The [workflow fixtures](check-runner-parity.py) check job behavior and reporting, including the path, coordinates, severity and redaction of problem matcher output.
- [runner_baseline.py](runner_baseline.py) checks the full set of workflow names, expected outcomes and nested results. Use the [review procedure](../docs/runner-compatibility.md#review-the-workflow-checks) when changing coverage.
- [Checkout](check-runner-checkout.py) runs against an isolated Git repository and checks effective authentication headers after cleanup, including Git config includes. [Setup-node](check-runner-setup-node.py) selects a runtime from the seeded tool cache.
- [Cache](check-runner-cache.py) saves, deletes and restores a file using the cache v2 API. It also runs `actions/setup-node` with Node 26.13.1, npm and a nested lockfile. One job saves a cold cache in its post action. A second installation restores it after the local cache directory has been removed. [Artifact transfer](check-runner-artifact.py) checks the uploaded ZIP, download, digest and action outputs.
- [Setup-uv](check-runner-setup-uv.py) seeds real `uv` and `uvx` executables from a verified Linux x64 wheel. The next step checks both executables on PATH, the selected Python version in `UV_PYTHON` and the action outputs. This job disables the dependency cache.
- [Docker Compose](check-runner-compose.py) verifies the setup action and Compose v5.8.1 binary by SHA-256. A temporary copy of the action routes its two download URLs to loopback. The consumer checks the installed Docker plugin or standalone binary by checksum and version. The fixture checks that the post action runs with caching disabled.
- [Docker metadata](check-runner-docker-metadata.py) checks image tags, tag names and OCI labels with synthetic job credentials and loopback repository metadata. It needs no Docker daemon.
- [GitHub Script](check-runner-github-script.py) calls a loopback REST service with the job token, follows a pagination link and checks the JSON output in a second step.
- [Trivy](check-runner-trivy.py) runs the pinned Commons composite and its nested action with a verified Trivy 0.77.0 binary. A synthetic rule distinguishes a clean file from one policy finding. Both jobs check the action outcome, report redaction and removal of the action's environment file. The local scanner uses no vulnerability database or remote cache.
- [Gitleaks](check-runner-gitleaks.py) runs the pinned Commons scanner against clean and marked synthetic commits. It verifies both direct rejection profiles, the separate report gate, and redaction in uploaded logs and reports.
- [Container security preparation](check-runner-security-prepare.py) executes the pinned Commons composite with local and GHCR inputs. It checks exporter settings and the release tag file, then requires specific error annotations for invalid inputs. These preparation jobs resolve nested actions and skip the scan, upload and publication steps.
- [Container security scans](check-runner-security-scan.py) feed synthetic Syft and Grype results through six Commons profiles. They check clean and failing conclusions, minimized and full reports, retention settings and the ZIP received from the pinned upload action by the [artifact fixture](runner_artifact_fixture.py).
- The [shared action fixture](check-runner-commons.py) verifies sanitized JSON and SARIF from the pinned `actions-commons/actions/prepare-report` composite. Another job runs its Go, JDK and Python composites and their pinned upstream setup actions. The job sets `RUNNER_TOOL_CACHE` to an empty value and supplies an invalid path in `RUNNER_TOOLSDIRECTORY`. It checks that actions find the default cache, then checks PATH, Java and Python environment variables, and a job output. The default fixture uses the invoking Python interpreter and small Go and Java path and version probes. See [installed compiler checks](#installed-compiler-checks) to test the actual toolchains.
- The [candidate fixture](runner_candidate.py) runs the pinned Commons `build-candidate` action twice per job to prepare and record local evidence. It uses a disposable Git commit, a two-platform scan report, and either fixed archive bytes or an immutable test digest. `verify-candidate` must return the expected release before a step changes the archive or the scan report. The verifier then has to reject the changed file, emit its specific checksum error and report a failed step outcome despite `continue-on-error`. The fixture never contacts a registry or publishes an image.
- [Process cleanup](check-runner-processes.py) starts a detached loopback service, verifies it from a later step and checks its lifetime after the job. It tests job-wide and per-process opt-outs separately.
- [Logs and summaries](check-runner-summaries.py) checks signed log uploads, masking, metadata and exact Markdown bytes for both listeners.
- [Large logs](check-runner-large-logs.py) checks 1,802 ordered records across signed append blocks, both Azure sealing modes and final metadata for the step and job.
- [Live logs](check-runner-live-logs.py) waits for a masked WebSocket message before releasing a running step. It also rejects a connection to check that the Rattle listener still archives both logs.
- [Mask hints](check-runner-mask-hints.py) verifies job-supplied regular expressions, including Unicode values, across live and archived output, summaries, annotations and job outputs.
- [Artifact subjects](check-runner-subjects.py) checks the command-file feature gate, file and OCI digests, duplicate declarations, the next step’s JSON snapshot, and the result of a missing file.
- [Local job monitor](check-runner-monitor.py) checks start and completion notifications with a synthetic loopback peer. It verifies the fixture token in memory, omits it from reports and checks that an unreachable monitor leaves the job running.
- [benchmark-runner-startup.py](benchmark-runner-startup.py) measures package size, CLI time and resident memory. [benchmark-runner-job.py](benchmark-runner-job.py) measures one-shot Bash jobs. Use `--steps 1 16` for simple scripts or `--workload busy`, `context`, `masking`, `output` or `background` to exercise one specific cost. The background workload needs Bash, awk, mkfifo and GNU timeout. Use `--reporting` for step updates, the [live console](runner_console.py) and signed log uploads. The three log workloads check the payload and ordering of every archived row with this flag. See the [benchmark methodology](../docs/runner-rattle-benchmarks.md). Run [checkout](check-runner-checkout.py) with `--benchmark-trials 10` for timed, verified checkouts.
- Use `--reporting --compare-curl 25 --trials 6` with the job benchmark to add a third set of runs on the same candidate with command-line curl forced. Each request gets a 25 ms delay on the local server. Keep the three-way output separate from the two-build CSV.
- [runner_benchmark_samples.py](runner_benchmark_samples.py) checks the five baseline timing files and emits CSV. Use `--runtime` for the [comparison between Rattle builds](../docs/runner-rattle-benchmarks.md#reproduce-the-runtime-comparison), with one CPU and all five additional job workloads. The [report tests](test_runner_benchmark_samples.py) recompute the published tables from the committed samples without running timing trials in CI.
- [update_runner_node.py](update_runner_node.py) checks the Linux and Alpine releases together. See [dependency maintenance](../docs/dependency-management.md).

### Installed compiler checks

To test real compilers, pass the installation directories for Go 1.27.4 and Temurin JDK 25.0.5. Use trusted local installations and invoke the fixture with the Python interpreter you want the job to use. For example, after extracting the runner under `_package`, run

```sh
python3 -B scripts/check-runner-commons.py \
  --rattle _package/bin/Runner.Listener \
  --compiler-roots /opt/go /opt/temurin-25 --timeout 240
```

This also runs the two regular Commons jobs. The extra job uses the pinned upstream setup actions directly. It checks action outputs and executable paths, runs a Go test without module downloads, compiles and runs Java and executes a Python unit test. The job must export `built=yes` to the loopback service. The fixture fetches and verifies the action archives, copies both toolchains into a temporary cache, and links Python to the invoking interpreter. Allow space for the installations and the temporary build outputs. The timeout applies to each listener invocation.

## Containers

With a local Docker daemon, build and check the same archive used by the compatibility suite. The commands below assume a fresh development layout.

```sh
./src/dev.sh layout Release
./src/dev.sh package Release
NODE="$PWD/_layout/externals/node24/bin/node" python3 scripts/check-runner-containers.py --rattle "$PWD/_layout/bin/Runner.Listener"
./scripts/check-runner-image.sh "_package/actions-runner-linux-x64-$(cat src/runnerversion).tar.gz" runner-rattle:ci
```

Inside the offline guest, [the container check](check-runner-containers.py) also starts a separate job against the guest’s Docker daemon. It builds from the pinned BusyBox filesystem with a build argument, then runs the local image with `--rm --network none`. The container verifies that it sees only loopback. The next workflow step reads its JSON report from `RUNNER_TEMP` and publishes a job output. The check verifies container removal and deletes the temporary tag. This workload requires a local Docker Engine even on a worker with remote BuildKit.

The image test leaves the named tag on the host for scanning. With a third argument specifying an unused output tar path, [check-runner-image.sh](check-runner-image.sh) uses the active Buildx builder instead. It boots a network-isolated Linux guest using QEMU software emulation. [engine-init.sh](engine-init.sh) runs a mounted listener, a [remote BuildKit job](#remote-buildkit-check) and finally the Docker Engine and loopback registry tests. The builder requires separate BuildKit and Docker success markers before exporting the tested image. The builder needs no host Docker socket or privileged container. BuildKit checks the sudoers syntax, the sudo executable and the runtime user’s group membership. Local Docker mode also invokes `sudo -n true` inside the running container.

[install-release-tools.sh](install-release-tools.sh) verifies the release tools by checksum. [publish-runner-image.sh](publish-runner-image.sh) checks the candidate archive, publishes it through Crane and verifies the digest before promotion. The [offline tests](test_publish_runner_image.py) substitute a fake registry client. Run them with `python3 -m unittest discover -s scripts`.

### Qualify a controller worker

To preserve the operator's job tools, start from a reviewed, unregistered Linux amd64 worker image pinned by digest. The [managed-worker target](../images/Dockerfile) replaces the old `bin` directory and runner scripts, retains the base's Node and Alpine Node runtimes, and runs as UID and GID 1001. It checks both executables and the existing Git, Docker and Buildx commands with networking disabled. Pass the base as an explicit argument to avoid changing the standalone release.

```sh
archive="_package/actions-runner-linux-x64-$(cat src/runnerversion).tar.gz"
(cd _package && sha256sum --check SHA256SUMS)
./scripts/check-runner-image.sh --worker-base "${WORKER_BASE:?set a reviewed image@sha256:digest}" \
  "$archive" runner-rattle:worker-test "$PWD/worker-test.tar"
```

This writes a local Docker archive through the selected Buildx builder. It never pushes, loads a daemon image or changes a controller. Use a clean base without runner credentials, including in earlier layers. The overlay replaces files in the visible filesystem. Underlying layers remain in the archive and need their own vulnerability and secret scans.

For a [single scheduled pilot](../docs/runner-compatibility.md#pilot-and-rollback), use a clean checkout of the approved runner commit in a private build. Check that the successful owner dispatch on `main` used `stage_pilot` with publishing disabled. Download the artifact identified by Contracts into an empty `_package` directory. Supply the full commit and the inner tarball SHA-256 from that job's summary, independently of the downloaded files.

```sh
archive="_package/actions-runner-linux-x64-$(cat src/runnerversion).tar.gz"
./scripts/check-runner-image.sh --worker-base "${WORKER_BASE:?reviewed image@sha256:digest}" \
  --pilot "${RUNNER_COMMIT:?approved runner commit}" "${ARCHIVE_SHA256:?approved tarball SHA-256}" \
  "$archive" runner-rattle:pilot "$PWD/worker.tar"
```

This mode checks the checkout, tarball, two-file checksum manifest and proof assumptions. The worker must report the approved revision with `./run.sh --commit`. Only this export requests the `io.javadevjt.rattle.pilot-guard=v1` and `org.opencontainers.image.revision` labels. Verify both on the resulting image and record its immutable image ID independently. A marker alone gives no provenance. Keep the private archive and its base out of public artifacts and registries.

In ordinary CI the standalone image supplies the worker base. With `--worker-base`, the selected private image supplies it. Both exports depend on the same successful guest run as the archive being built. The [guest](../images/Dockerfile) takes the installed listener, worker, scripts and both Node executables from the overlay. It excludes the rest of the base home directory.

The [mounted job](check-runner-mounted.py) runs as UID and GID 1001 with read-only mounts, mixed JIT setting types, both operator hooks and one-job shutdown. A synthetic regex hint and a secret variable exercise masking on both output streams, step and job logs, and the summary. The job must publish progress and deliver the masked uploads to a loopback Results service. The guest also checks rejection of a substituted broker GUID and a rerun before setup, followed by one successful approved delivery. It uses its own Linux userspace. Verify the deployment tools, controller mounts and production-equivalent BuildKit connection on an isolated controller with the actual archive. Keep fleet-wide image selection unchanged during that test. See the [qualification and rollback checklist](../docs/runner-compatibility.md#pilot-and-rollback).

### Remote BuildKit check

The [guest builder](../images/Dockerfile) downloads the pinned Commons, setup-buildx, build-push and two login action archives before boot and verifies their SHA-256 digests. The [tool build](build-runner-tools.sh) selects the BuildKit version from the compiled Buildx plugin. Only the test guest receives the BuildKit daemon.

The [guest assembly script](assemble-runner-guest.sh) reads the verified tools, fixture and selected worker through read-only mounts in one network-disabled step. This avoids a full filesystem copy for each binary on builders that copy their parent snapshot. Only the installed runner, its launcher scripts, package marker and Node runtimes are taken from the worker. The input mounts stay out of the initramfs.

Inside the disconnected guest, [buildkit-test.sh](buildkit-test.sh) creates a temporary certificate authority, a remote builder and an HTTPS registry on loopback. The [job](check-runner-buildkit.py) requires TLS 1.2 or later and a verified server certificate. It checks the HTTP/2 connection preface so a late rejection of a missing client certificate also fails the connection. Under UID 1001, two login actions authenticate to separate registry names with a password generated at boot. The Commons setup action configures the remote driver through read-only client files. The job uses the same pinned Docker action directly and through Commons `build-image`. The direct build exports a local file and checks its revision. The pinned action skips the image ID file for local exporters, so the job requires an empty image ID for this step. The composite exports an OCI archive and pushes a Linux x64 scratch image to the guest registry. The job checks the composite’s image ID and digest against Buildx metadata. This job has no Docker socket.

The same job runs Commons `build-image-cli` twice. The first run selects a named stage with a cache-only output and a no-cache filter. The second writes a Docker archive, logs and Buildx metadata. The verifier reads the archive directly, checks both tags and the labels, matches the configuration digest to the metadata and checks the uncompressed layer digest and file contents.

The [OCI verifier](runner_oci.py) checks descriptor sizes and digests, platform, revision and layer contents. It connects directly to the guest registry with proxies and redirects disabled. It requires HTTP 401 for the anonymous read, then authenticates and checks that the manifest at the tag matches the action and archive digests. The guest checks the job logs and completion for exposed credentials, verifies both hooks and unchanged JIT files, and checks that post actions removed both logins and the builder. Fleet admission, the actual private worker image and production registry permissions require separate qualification.

## Service management

[create-latest-svc.sh](create-latest-svc.sh) requires an explicit archive and SHA-256. It checks the `rattle-linux-x64` marker before executing packaged scripts. Set `ACTIONS_RUNNER_INPUT_PAT` through the environment for configure and [remove-svc.sh](remove-svc.sh). See [systemd automation](../docs/automate.md) for the commands.

[delete.sh](delete.sh) deletes an offline registration by scope and runner name and uses its separate `RUNNER_CFG_PAT` input.
