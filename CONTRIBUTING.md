# Contributing to the Rattle runner

Use **[javaDevJT/runner](https://github.com/javaDevJT/runner)** for changes to this Linux x64 fork. GitHub may suggest `actions/runner` when you compare branches. Check the base repository before opening an issue or pull request.

## Pick a starting point

- [Report a bug](https://github.com/javaDevJT/runner/issues/new/choose) with a small reproduction. A matching run on the official runner helps isolate compatibility issues.
- [Ask for help](https://github.com/javaDevJT/runner/discussions/categories/q-a) or [discuss a design](https://github.com/javaDevJT/runner/discussions/categories/ideas) before spending time on a large change.
- [Share a benchmark](https://github.com/javaDevJT/runner/discussions/categories/show-and-tell) with both source revisions, build options, workload, host and individual timings. The [benchmark guide](docs/runner-rattle-benchmarks.md#how-to-reproduce) explains our baseline.

**All of these channels are public.** Remove credentials, real job payloads, internal URLs, runner configuration and raw logs from examples. If you suspect a security vulnerability, keep the details private. Ask the owner for a private contact without disclosing the issue.

## Send a pull request

1. Branch from the latest `main` in this fork. Keep the change small enough to review independently.
2. Check [where to make a change](docs/contribute.md#where-to-make-a-change). For a behavioral change, add a reproduction and test the observable result. If a verified rule changes, update its contract and [negative controls](docs/contribute.md#add-a-verified-decision).
3. Run the [checks relevant to your change](docs/contribute.md#reproduce-the-pull-request-checks). For a documentation fix, check the rendered page and links. Tell us which checks you ran and any you could not run.
4. [Compare your branch](https://github.com/javaDevJT/runner/compare) against **`javaDevJT/runner:main`**. Include the expected result, what changed and any intentional difference from the upstream runner.

## How checks start

Anyone can propose a change. The private runner pool starts PR checks automatically only for the owner's own work. For other contributions the owner reviews the revision and [starts CI separately](docs/contribute.md#owner-controlled-pr-checks). Fork branches never run directly on the private pool. A pending approval or a skipped job is normal and does not verify the patch.

You do not need a registration token, a label or access to the private runners to contribute. If you update your branch, mention what changed so the owner can review the new revision.
