# Develop the Linux x64 runner

Start with the [build requirements](runner-rattle.md#build-and-check) and [compatibility matrix](runner-compatibility.md). The runner source lives under [src/Runner.Rattle](../src/Runner.Rattle). The [VS Code tasks](contribute/vscode.md) use the same developer commands.

## Maintaining the Rattle port

Rattle lets a maintainer put a rule beside the code that implements it. For example, [the process policy](../src/Runner.Rattle/policy/src/lib.rt) requires a positive, non-system PID and a tracking marker before termination. Changing the predicate to admit an unmarked PID breaks the proof. A [negative control](../src/Runner.Rattle/policy/mutations.json) makes that change in a temporary copy to check that CI still rejects it. Tests of the [Linux implementation](../src/Runner.Rattle/process.c) cover the separate question of which process the kernel identifies.

The [build](../src/Runner.Rattle/BUILD.bazel) checks the foreign functions the program relies on against [a reviewed list](../src/Runner.Rattle/foreign-contracts.txt). Adding another native operation produces a visible change to the trust boundary. Keeping policy in a separate total module lets reviewers check scheduling and failure handling without working through HTTP requests, filesystem access or process management.

Some simplification comes from the chosen scope. The [original source](https://github.com/actions/runner/tree/55f52e57985ab40b2bce0e5747564787525abaae/src) has nine C# projects including tests and a Windows service. This distribution builds one Linux x64 executable with separate listener and worker processes. It no longer ships a .NET runtime. It still depends on native code, Node, shell scripts and an independently pinned compiler.

The main maintenance cost is tracking changes in GitHub's protocol, action metadata and expression semantics. The compiler cannot check those against GitHub. For a new upstream revision, inspect the changed C# code, update the [source map](../src/Runner.Rattle/tests/proof_sources.py) and review the affected postconditions. Exercise each I/O boundary with a fixture that can observe a failure. The [compatibility matrix](runner-compatibility.md) maps each workload to its tests and the checks that still require a real installation.

### Where to make a change

| Change | Start here | Verify the behavior |
| --- | --- | --- |
| Registration, migration or job dispatch | [Registration](../src/Runner.Rattle/src/registration.rt), [JIT configuration](../src/Runner.Rattle/src/jit.rt), [listener](../src/Runner.Rattle/src/listener.rt) | [Configuration](../src/Runner.Rattle/tests/configuration_smoke.py), [broker](../src/Runner.Rattle/tests/protocol_smoke.py) and [legacy](../src/Runner.Rattle/tests/legacy_protocol_smoke.py) tests |
| Workflow syntax or action metadata | [Expressions](../src/Runner.Rattle/src/expressions.rt), [action manifests](../src/Runner.Rattle/src/action_manifest.rt) | Add a job to the [workflow fixtures](../scripts/check-runner-parity.py) and check the observable output of the action. |
| Step files or environment | [Step setup](../src/Runner.Rattle/src/main.rt), [command parser](../src/Runner.Rattle/src/file_commands.rt), [worker](../src/Runner.Rattle/src/worker.rt) | Test the host and [container paths](../scripts/check-runner-containers.py). The [artifact subject test](../scripts/check-runner-subjects.py) checks what a later step sees. |
| Masking or logs | [Workflow commands](../src/Runner.Rattle/src/action_commands.rt), [live console](../src/Runner.Rattle/src/live_console.rt), [archived results](../src/Runner.Rattle/src/results.rt) | Use the same synthetic marker across [live, archived and summary output](../scripts/check-runner-mask-hints.py). |
| Scheduling or process ownership | [Policy](../src/Runner.Rattle/policy/src/lib.rt), [process tracking](../src/Runner.Rattle/src/job_processes.rt) | Pair a [negative proof control](../src/Runner.Rattle/tests/proof_negative.py) with a [real process test](../scripts/check-runner-processes.py). |

## Add a verified decision

1. Keep I/O in the runtime. Move a deterministic computation into a small `#![total]` library. Give it named postconditions for both accepted and rejected inputs. Use a separate AnTT specification for recursive definitions and record loop invariants in the library's proof module.
2. Call the function from production. Each runtime module must use a verified decision, and each verified decision needs a production caller. Classify the rule in the [source map](../src/Runner.Rattle/tests/proof_sources.py) as an upstream rule or a local constraint. Add new libraries to the [build dependencies](../src/Runner.Rattle/BUILD.bazel) and [reviewed inventory](../src/Runner.Rattle/tests/proof_inventory.py). Keep each library in one `src/lib.rt` with the opening brace of each function body in column one so the inventory can find the body.
3. Add a unique implementation change in the library's `mutations.json`. Each case names the function, clause, original source and mutation. For a compiler diagnostic with an unnamed return goal, quote the failed proposition from the specification in `expected`.
4. Run `./src/dev.sh prove Release` with [the original revision available](runner-rattle.md#build-and-check). The source check and production build must succeed. Every changed copy must fail its own named proof obligation. A syntax error, an unrelated failed theorem or a missing result fails the suite. Add a separate behavior test for the runtime call site.

## Reproduce the pull request checks

```sh
./scripts/check-workflows.sh
python3 -m unittest discover -s scripts -p 'test_*.py'
./src/Runner.Rattle/tests/linux.sh
./src/dev.sh prove Release
./src/dev.sh test Release
./src/dev.sh package Release
./scripts/check-runner-workflows.sh > workflows.jsonl
```

The Linux tests require a compiler with AddressSanitizer and UndefinedBehaviorSanitizer. The native coverage run also uses GCC and its matching `gcov` with JSON output. It checks all 18 imports against the [reviewed contracts](../src/Runner.Rattle/foreign-contracts.txt), using a fresh directory for each run. The toolchain bootstrap pins Rattle and verifies the community build. Set `RUNNER_BUILD_JOBS` and `RUNNER_BUILD_MEMORY_MB` to constrain Bazel on a smaller machine. Use an absolute `RUNNER_BAZEL_CACHE` to share a local disk cache across builds. Keep caches for untrusted submissions separate from release builds.

- A behavioral change needs a fixture that would have failed before the change. Use the C# implementation to establish the expected result. For a focused check, run `./src/dev.sh layout Release` and `python3 scripts/check-runner-parity.py --rattle _layout/bin/Runner.Listener --case hash-files`. The full suite also checks the report inventory.
- A new foreign operation changes the proof boundary. Review the C implementation, header, Rattle binding and negative cases. Compare the emitted assumptions with `foreign-contracts.txt` before updating the snapshot.
- Changes to the [hashFiles helper](../src/Misc/expressionFunc/hashFiles/README.md) must reproduce its checked-in bundle. Changes to hooks or container execution also need [Docker verification](../scripts/README.md#containers).
- A clean Semgrep summary can still include timeouts or parser warnings. Inspect `runs[].invocations[].toolExecutionNotifications` in the SARIF report. If a rule times out on the generated helper, rerun it with a longer limit and inspect the new report.

  ```sh
  report=$(mktemp)
  semgrep scan --config p/security-audit --metrics=off --error \
    --timeout 150 --timeout-threshold 0 --sarif --output "$report" \
    src/Misc/layoutbin/hashFiles/index.js
  jq '.runs[].invocations[].toolExecutionNotifications[]?' "$report"
  ```

- Use synthetic job payloads and temporary directories. Keep real runner configurations, access tokens, signed upload URLs and unredacted logs out of issues and test artifacts.

## CI and releases

Full-suite pull requests run a [paired optimizer comparison](runner-rattle-benchmarks.md#isolating-compiler-optimization) inside the Linux build after the Release candidate has been saved. The comparison uses a temporary copy, keeping the tested package unchanged. The job log shows each listener's size, individual timings and the medians for each workload.

[Runner CI](../.github/workflows/build.yml) checks eligible pull requests, pushes to `main` and `releases/**`, daily builds and owner dispatches. The [PR policy](#owner-controlled-pr-checks) applies before private workers are assigned. The `pull_request` event keeps caches [scoped to the PR](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching#restrictions-for-accessing-a-cache). Each PR checkout uses the event's exact head SHA without retaining credentials.

The private TrueNAS pool uses `truenas-runner-rattle-storage-8g` for ordinary jobs, 16 GiB for CodeQL and Renovate, 20 GiB for mutation jobs and 24 GiB for the Linux package and image jobs. These limits cover job storage. The [build environment](../images/ci.Dockerfile) runs the compiler and native tests on the job's authenticated BuildKit instance. The default context contains only the selected files under `src/`. The `runner-reference` context supplies the pinned upstream checkout. The `runner-docs` context supplies the [protocol guide](runner-github-protocol.md) that the proof tests check against the package inventory.

The Linux job runs sanitizers, then `prove-protocol` checks the pinned C# source, both complete inventories and the [selected protocol libraries](#pull-request-proof-selection). The [CI build](../images/ci.Dockerfile) frees those outputs before `test` proves the runner and all its production libraries, runs its tests and checks the listener against the reviewed foreign contracts. The package step reuses that runner and exports the only candidate. Bazel clears its outputs again before BuildKit saves the layer. The build reports available bytes and inodes around the first cleanup and on exit. Local `prove` and `prove-positive` still build the runner and protocol proofs together and keep their outputs.

In parallel, four private workers run up to three Bazel jobs each for negative controls. Each worker has 330 minutes for a cold build, both suites and cleanup. The [assignment](../src/Runner.Rattle/tests/proof_batches.py) distributes production cases round-robin in groups that share a Bazel output directory. For protocol cases, it uses the [reviewed dependency graph](../src/Runner.Rattle/github_protocol/check.py) to group related checks on the same worker. This reduces how often separate workers rebuild the same libraries. New cases enter the matrix automatically.

For a sizing baseline, [the build at `c71e592d`](https://github.com/javaDevJT/runner/actions/runs/51931524495) split 1,129 production and 5,019 protocol cases across four workers. Their BuildKit mutation steps reached the last check in 222–225 minutes. The [worker with the least free space at cleanup](https://github.com/javaDevJT/runner/actions/runs/51931524495/job/160561442594) reported 4.25 GiB available just before cleanup and 14.20 GiB afterwards. These readings can miss an earlier peak. Check both time and disk space again when expanding the inventories.

The source job checks that the four assignments cover each selected control exactly once. Workers check both verified counts against their assignments before reporting success. A worker assigned zero cases in both suites can report that explicitly and avoid starting a build. `Contracts` requires four matching reports, including the matrix size, production count and protocol count for each index. When resizing the matrix, update the planner, the output keys and the checks in `Contracts`. The four workers and concurrent Linux package or image job reserve 104 GiB of job storage. Check the shared fleet budget before increasing `max-parallel`.

The [image test](../scripts/README.md) boots its own disposable Docker Engine. Its builder can copy the full filesystem for each snapshot, so the managed worker installs the binaries and launchers in one step. Each BuildKit job calls `ci-storage-efficiency` to collect storage use when enabled.

Pinned [actions-commons](https://github.com/javaDevJT/actions-commons) workflows and actions supply secret scanning, Semgrep, Python, Node, private BuildKit, image inventory and vulnerability scanning, dependency scope validation, artifact audits and build receipts. [CodeQL](../.github/workflows/codeql.yml) analyzes workflows, the C interface, JavaScript and Python. Rattle has its own compiler and test gates.

The `Contracts` job requires all source, proof, helper, compatibility and image jobs to succeed. It runs after a failed check and skips [canceled workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions#always) so a superseded revision can release the concurrency group without waiting for another private worker. The tests and image build download the archive created by the proof job and check its SHA-256. The separate Renovate verification workflow checks dependency changes. See [dependency management](dependency-management.md) for the manual release procedure.

After `Contracts` and any requested release succeed, [Runner CI](../.github/workflows/build.yml) removes the temporary Linux package and any image archive by their upload IDs. The cleanup job checks the run and candidate name before each deletion and never checks out branch code. Workflow and security reports stay available for 14 days. Release assets and the published image are unaffected.

### Owner-controlled PR checks

Anyone can [contribute](../CONTRIBUTING.md). Only `javaDevJT` (account ID `123842956`) can request a PR run in `javaDevJT/runner`. Runner CI, its CodeQL call and Renovate verification use the same conditions.

| PR source | How to run checks |
| --- | --- |
| Owner's branch in this repository | Opening, updating or reopening the owner's PR as the owner starts checks automatically. |
| Another author, including an update bot, on a branch in this repository | Review the head and apply `ci:<full head SHA>` as the owner. Only the act of adding the matching label starts checks. |
| Another fork | Review the patch on isolated infrastructure first. Once trusted, bring the reviewed commit onto a new branch here and open an owner PR for that commit. Link the original contribution and preserve its authorship. |

Never approve a fork workflow for access to the private pool. Keep **Require approval for all external contributors** in Settings → Actions → General. GitHub lets [anyone with write access approve fork workflows](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/approve-runs-from-forks), including changes to the workflows themselves. Keep write access limited to the owner. Review scripts, workflow files, actions, build inputs and dependencies before promoting a patch.

**Same-repository example.** Copy the full commit ID you reviewed. In [Labels](https://github.com/javaDevJT/runner/labels), create a label such as `ci:0123456789abcdef0123456789abcdef01234567` using that ID. Apply it to the PR. If the author pushed a different commit before you applied the label, the hashes will differ and no worker will start. You can delete the label once the run starts. A later push cannot reuse it.

**Outside contribution.** Fetch the submitted head into a clean review clone with `origin` pointing to `javaDevJT/runner`. Replace `42` and the example hash with the PR number and full SHA reviewed in isolation. The empty lease requires that the destination branch be new.

```sh
pr=42
reviewed=0123456789abcdef0123456789abcdef01234567
branch="refs/heads/review/$pr/$reviewed"
git fetch --no-tags origin "refs/pull/$pr/head" &&
  test "$(git rev-parse FETCH_HEAD)" = "$reviewed" &&
  git push --force-with-lease="$branch:" origin "$reviewed:$branch"
```

Confirm that **Contracts** and **Renovate dependency CI** actually ran on the reviewed SHA before merging. A [skipped job can satisfy a required check](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-jobs-with-conditions). A new commit needs a new review. The owner can retry an authorized run on its original revision. Re-running a rejected event does not grant access.

### Pull request proof selection

The [planner](../src/Runner.Rattle/tests/proof_impact.py) compares the checked-out PR head with its unique merge base against the event's base SHA. The workflow summary shows the proposed scope and the actual worker assignments. The repository variable `RUNNER_PROOF_MODE` controls the rollout.

| Value | Pull request behavior |
| --- | --- |
| `shadow` (default) | Show the proposed selection and run the full suite. |
| `affected` | Run the selected protocol proofs and mutation cases after validating both inventories. |
| `full` or an unknown value | Run the full suite without diff selection. |

Review shadow summaries before enabling `affected`. Set `full` to disable selection immediately. Pushes, scheduled checks and manual runs including releases always run the full suite.

An edit to a library selects that library and every protocol library that depends on it, directly or indirectly. For a runtime module the planner includes policies called in either revision. It accounts for changed control rows and per-library contract hashes. Edits confined to the root README or Markdown files under `docs/` can leave the protocol and mutation selections empty. The runner build, native tests, source checks and package verification still run.

Missing or ambiguous history, additions, deletions, renames, build graph edits, shared tables, entry points, foreign bindings, tooling and unrecognized paths select the full suite. A missing or stale plan between jobs fails validation. To preview a PR locally with the exact base commit available, run

```sh
python3 -B src/Runner.Rattle/tests/proof_impact.py plan \
  --base "$(git rev-parse origin/main)" --head "$(git rev-parse HEAD)" --mode affected
```

Failed, canceled and Dependabot runs rely on two-day candidate expiry, as does a run where the API refuses cleanup. Use **Re-run failed jobs** while the inputs are available. Once the package has been deleted or expired, use **Re-run all jobs** to rebuild it.
