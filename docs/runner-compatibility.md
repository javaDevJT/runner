# Linux x64 compatibility baseline

Use this matrix to decide which jobs to pilot. The reference is the official `actions/runner` **2.339.0** Linux x64 distribution plus the original source at `55f52e57985ab40b2bce0e5747564787525abaae`. Keep the official runner available until the workloads you depend on have passed on your own service.

## Reproduce the comparison

```sh
./src/dev.sh prove Release
./src/dev.sh test Release
./src/dev.sh package Release
./scripts/check-runner-baseline.sh
```

The [baseline script](../scripts/check-runner-baseline.sh) checks the reference archive's SHA-256 and extracts both packages. Each listener runs one job at a time against a [loopback service](../scripts/runner_fixture.py) using fresh configuration, a temporary workspace and synthetic credentials. The fixture verifies the SHA-256 of each pinned GitHub action archive before serving it through local Launch and archive endpoints. It checks authentication separately for resolution and download, and expects one download per repository and ref in a job. Git, cache, artifact storage and Results requests also stay local.

The [checkout comparison](../scripts/check-runner-checkout.py) verifies the Git commit, outputs and credential cleanup. [Setup-node](../scripts/check-runner-setup-node.py) selects the seeded runtime and checks the action output and the next step’s PATH. [Cache](../scripts/check-runner-cache.py) saves a file, removes it, restores it and checks the hit and matched keys. [Upload and download](../scripts/check-runner-artifact.py) compare the ZIP bytes, SHA-256, artifact ID, destination and restored file. The [actions-commons comparison](../scripts/check-runner-commons.py) runs the shared reporting composite action and checks that the same sanitized findings reach JSON and SARIF.

The [comparison](../scripts/check-runner-parity.py) checks the expected outcome and filesystem trace independently for **each** listener, then compares their completion requests. It checks setup, workflow and post-action records, order, IDs of submitted steps, status, conclusion, annotations, job outputs and environment URL. Newly allocated UUIDs and timestamps must be present where required. Their literal values and non-file log offsets can vary between implementations.

### Review the baseline

The full run checks [82 comparison reports and six process checks](../scripts/runner-baseline.txt). Fourteen workflow cases must fail on both listeners, including invalid commands, expression errors and failed cleanup steps. Some reports group several jobs. The [inventory check](../scripts/runner_baseline.py) rejects missing, duplicate and unexpected reports as well as changes in a job's expected conclusion or a child process's fate.

Both encoded and mounted JIT cases cover string-valued IDs and flags. The mounted cases verify that the listener leaves controller-owned files intact. The environment cases check that ordinary workflow keys with a `GITHUB_` or `RUNNER_` prefix survive into both the next process and its expression context.

Use `./scripts/check-runner-baseline.sh --case file-command-context` for one workflow. A filtered run skips the inventory. For a coverage change, run the full suite, review its output and include the intended inventory diff in the same pull request. The following commands keep the existing baseline intact.

```bash
set -o pipefail
./scripts/check-runner-baseline.sh > parity.jsonl
# After reviewing any failures, compare the recorded outcomes.
diff -u scripts/runner-baseline.txt <(python3 scripts/runner_baseline.py --inventory parity.jsonl)
```

Keep the raw JSON in a file when running this check inside Actions. Several negative tests include literal workflow commands in their annotations. Printing those lines can cause the host runner to execute a command from the test case. CI uploads the file as the parity artifact and prints the verified counts separately.

## Coverage by workload

| Workload | Evidence | Remaining check before deployment |
| --- | --- | --- |
| Install, register and migrate | [Configuration tests](../src/Runner.Rattle/tests/configuration_smoke.py) exercise CLI options, settings import, literal environment parsing and service state. | Verify the identity, runner group, labels, proxy and permissions on the target host. |
| GitHub.com and broker protocol | [Protocol tests](../src/Runner.Rattle/tests/protocol_smoke.py) exercise registration, JIT, OAuth endpoint selection, job acquisition, renewal, cancellation, Results uploads and cleanup. | Confirm live connectivity, authentication, reconnect behavior and the job UI on the target service. |
| Linux supervision | The protocol fixture inspects the listener and worker paths through `/proc`. Listener shutdown must report cancellation. Abrupt worker loss must report failure. An update with different worker bytes must be rejected even with a valid archive checksum. | Verify the controller can identify both processes in its PID namespace and handle storage pressure on an isolated instance. |
| GitHub Enterprise Server | [Legacy tests](../src/Runner.Rattle/tests/legacy_protocol_smoke.py) cover encrypted jobs, configuration refresh, session recreation, timeline reporting and broker migration. | Exercise the actual GHES version and its configured endpoints. |
| Bash and sh jobs | Differential tests cover file commands, legacy and current output commands, masking, PATH changes, defaults, conditions, failure cleanup, continued errors, annotations and environment URLs. | Exercise custom shells, operator hooks, timeouts and cancellation in your own workloads. |
| Problem matchers | Both listeners load a matcher, redact a captured secret, retain it for the next step and remove it by owner. Another case checks multiline loops, interrupted matches, colored output and removal by file. | Check the workflow's own compiler output and file paths. The bundled Node runtime evaluates patterns, so .NET-specific regex extensions can differ. |
| Live output | A [WebSocket fixture](../scripts/check-runner-live-logs.py) checks the bearer credential, step ID, line number and masked output while the command is still running. Another run refuses the connection and checks both archives. | Inspect the Actions UI on your network. The live feed is best effort. Interruptions or heavy output can drop messages. Runner-generated diagnostics and grouping can differ. |
| Job-supplied masking | The [mask hint comparison](../scripts/check-runner-mask-hints.py) checks live and archived output, annotations, Markdown summaries and job output filtering. Both listeners hide two synthetic values while preserving a close nonmatch. Boolean `ACTIONS_STEP_DEBUG` and `ACTIONS_RUNNER_DEBUG` values stay visible unless independently masked. | Check patterns used by your service against the [expression limits](#limits). The Rattle worker uses the packaged Node regular expression engine. |
| Logs and summaries | [Upload tests](../scripts/check-runner-summaries.py) check step logs, combined job output and the exact Markdown bytes of both summaries. They verify secret masking, order, signed PUTs and final metadata. A [2.8 MB fixture](../scripts/check-runner-large-logs.py) compares multiple blocks and the final [Azure seal](https://learn.microsoft.com/en-us/rest/api/storageservices/append-blob-seal) with `system.github.results_upload_with_sdk` enabled. With the flag off, 2.339.0 raises a duplicate `Content-Type` error during creation. The fixture checks Rattle’s inline seal independently. | This runner uploads logs on completion and bounds each step log and the combined log at 32 MiB each. Register masks [before printing secrets](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands#masking-a-value-in-a-log). |
| Post actions | The reference and candidate run cleanup in reverse order, restore separate action state and report one cleanup record for a composite. Cases cover skipped cleanup, a failed main action, and continued or unhandled failures in direct and nested post actions. The timeline also includes a parent cleanup record for local child actions with no post script or a false condition. | Check the workflow's own cleanup conditions, cancellation and service dependencies. |
| Background steps | A foreground script waits for a signal from a concurrent step. Additional cases cover Node actions with post steps, explicit, partial and implicit waits, cancellation, capacity limits, skipped steps and continued or unhandled failures. | Check concurrency in composite and container actions, long jobs and cancellation during network operations. |
| Detached processes | A [two-step fixture](../scripts/check-runner-processes.py) checks that a detached loopback service is cleaned up after the job. Disabling `process.clean` or clearing `RUNNER_TRACKING_ID` must let the service survive until the fixture stops it. | Verify subreaping and PID file descriptor support in the target worker's kernel and container policy. |
| Mounted workers | Both listeners run a workflow with JavaScript start and completion hooks using the three JIT files. The reference can unlink its disposable copies. The candidate must leave the mounted files unchanged and run in a read-only directory. Protocol tests also reject a second listener on the same file. | Pilot a disposable registered worker with the real storage policy, Node launcher and mount layout. |
| Local job monitor | A [loopback test](../scripts/check-runner-monitor.py) verifies the job ID, synthetic credential, service URL, notification order and matching listener PID. A second job must succeed when the monitor is unavailable. | Only a trusted IPv4 loopback monitor is supported. Review [operator access](runner-rattle.md#local-job-monitor) before enabling it. |
| Identity and reporting | Shell and Node requests exercise the OIDC endpoint with a custom audience and a synthetic token. Checks cover absent permissions, masked outputs and deployment URLs, completion warnings, annotation feature flags and valid line and column ranges. | Confirm the live issuer, relying party and job UI with an approved test identity. |
| Expressions | The [expression fixtures](../scripts/check-runner-parity.py) compare Unicode, numbers, projections, `hashFiles` and the exact text of `toJSON`. They pass invalid JSON in unused arguments to check that `case`, `format`, `join` and string predicates skip them. | Check the conditions and argument types in your own workflows. |
| Expression failures | An invalid environment or condition fails the affected step. Later `failure()`, `always()` and post actions must still run. The comparison checks the error message, severity and step number while excluding .NET stack frames. It also checks that `continue-on-error` sees the background step's environment and the state at post execution. | Verify the diagnostic and cleanup order in the Actions UI. |
| Actions | Differential tests cover Node lifecycle and state, nested outputs, folded YAML and inline mappings and sequences for inputs, steps, environment values and outputs. Protocol tests include remote action resolution. | Check the exact versions, permissions and private repositories you use. |
| GitHub context | Jobs exercise action and job names, event file restoration, enterprise API defaults and service-supplied contexts. | Check each enterprise host and nonstandard network route. |
| Cache and artifacts | The published cache, upload-artifact and download-artifact actions run against local service fixtures. Both listeners must agree on keys, outputs, digests and restored bytes. | Validate live retention and access policies, large uploads, retries and cross-job retrieval. |
| Artifact declarations | With `actions_runner_allow_artifacts_file` or `ACTIONS_RUNNER_ALLOW_ARTIFACTS_FILE` enabled, [file and OCI declarations](../scripts/check-runner-subjects.py) in `GITHUB_ARTIFACTS` become a sorted `GITHUB_ARTIFACTS_LIST` snapshot for later steps. Files use SHA-256. OCI references require a SHA-256, SHA-384 or SHA-512 digest. A missing file fails that step. These commands do not upload files. | Confirm the flag and downstream use of the subject list on your service. |
| Docker and hooks | [Container tests](../scripts/check-runner-containers.py) run a real service, job container and registry action on a disposable Docker Engine. They check service discovery, port mapping, shared files, outputs and cleanup. Other tests exercise CLI and JavaScript hooks. [Image checks](../scripts/check-runner-image.sh) exercise the packaged image. | Validate the target engine, network, private registry, service health checks and any Kubernetes hook implementation. |
| Updates | The updater checks the offered archive, version, checksum and Rattle package layout. The negative cases include malformed packages. | Deploy new releases from this fork. The official C# package is incompatible with the native installation. |

## Limits

- Artifact declarations are limited to 1 MiB per command file and 500 distinct subjects per job. For job containers and Docker actions, the runner resolves files in the mounted workspace and temporary directory. Custom volume paths are unsupported.

- [Mask hints](../src/Runner.Rattle/src/mask_hints.rt) support up to 64 patterns totaling 64 KiB. The worker accepts the common JavaScript and .NET pattern subset, including leading `(?i)`, `(?m)` and `(?s)` flags. Engine-specific features such as balancing groups and Unicode word boundaries can differ. A compilation failure stops the job before steps start. A timeout or more than 65,536 matches in a scan suppresses subsequent output and job outputs. Check the worker diagnostics when a job produces only `***`.

- The [matcher implementation](../src/Runner.Rattle/src/problem_matcher.rt) permits up to 256 active patterns, a 1 MiB matcher file and 8 MiB of extracted captures per batch. A timed-out or oversized capture batch produces a warning.

- Only glibc Linux x86-64 runner hosts are targeted. The included Alpine Node runtime is for job containers.
- Action metadata uses a bounded YAML and JSON parser. Multiple YAML documents, anchors, aliases and arbitrary YAML types are outside its supported subset. Test unusual expression coercions, metadata and features against the exact workflow.
- A loopback job cannot certify GitHub-hosted behavior, all job-level reporting, organization policy or an Actions Runner Controller cluster. The [proof boundary](runner-rattle.md#what-the-proof-covers) also leaves runtime integrations outside the theorem.
- A self-hosted job executes with the service account's privileges. Use disposable, isolated capacity for untrusted code. Keep installation credentials separate from workspaces. Do not start an upstream listener alongside a migrated identity.

## Pilot and rollback

Use a separate ephemeral registration and a distinct runner label in a controlled repository. Run the same revision on the original and candidate with equivalent job permissions. Compare the checks UI, checkout SHA, step and job outputs, cache restoration, artifacts, log masking, cancellation, post actions and resource cleanup. Repeat the jobs that use your own hooks, service containers and network routes. Retain a redacted failing fixture for each difference. Follow [migration and rollback](runner-rattle.md#move-an-existing-runner) when the pilot is satisfactory.
