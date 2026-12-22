# Develop the Linux x64 runner

Start with the [build requirements](runner-rattle.md#build-and-check) and [compatibility matrix](runner-compatibility.md). The runner source lives under [src/Runner.Rattle](../src/Runner.Rattle). The [VS Code tasks](contribute/vscode.md) use the same developer commands.

## Reproduce the pull request checks

```sh
./scripts/check-workflows.sh
python3 -m unittest discover -s scripts -p 'test_*.py'
./src/Runner.Rattle/tests/linux.sh
./src/dev.sh prove Release
./src/dev.sh test Release
./src/dev.sh package Release
./scripts/check-runner-baseline.sh
```

The Linux tests require a compiler with AddressSanitizer and UndefinedBehaviorSanitizer. The toolchain bootstrap pins Rattle and verifies the community build. Set `RUNNER_BUILD_JOBS` and `RUNNER_BUILD_MEMORY_MB` to constrain Bazel on a smaller machine. Use an absolute `RUNNER_BAZEL_CACHE` to share a local disk cache across builds. Keep caches for untrusted submissions separate from release builds.

- A behavioral change needs a fixture that would have failed before the change. Prefer a job that runs on both packages and asserts its observable side effects. Run `./scripts/check-runner-baseline.sh --case hash-files` to isolate one case.
- A new foreign operation changes the proof boundary. Review the C implementation, header, Rattle binding and negative cases. Compare the emitted assumptions with `foreign-contracts.txt` before updating the snapshot.
- Changes to the [hashFiles helper](../src/Misc/expressionFunc/hashFiles/README.md) must reproduce its checked-in bundle. Changes to hooks or container execution also need [Docker verification](../scripts/README.md#containers).
- Use synthetic job payloads and temporary directories. Keep real runner configurations, access tokens, signed upload URLs and unredacted logs out of issues and test artifacts.

## CI and releases

[Runner CI](../.github/workflows/build.yml) validates pull requests and pushes to `main` and release branches. GitHub-hosted Linux machines run the checks. The shared [actions-commons](https://github.com/javaDevJT/actions-commons) actions supply secret scanning, Semgrep, Node setup, image inventory and vulnerability scanning, dependency scope validation and build receipts. [CodeQL](../.github/workflows/codeql.yml) analyzes Actions workflows, the C interface, JavaScript and Python. Rattle has its own compiler and test gates.

The `Contracts` job requires all source, proof, helper, compatibility and image jobs to succeed. The tests and image build download the archive created by the proof job and check its SHA-256. The separate Renovate verification workflow checks dependency changes. See [dependency management](dependency-management.md) for the manual release procedure.
