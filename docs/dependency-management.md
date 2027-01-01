# Dependency maintenance and releases

## Automated proposals

[Renovate](../renovate.json) sets a minimum release age of one day and leaves merging to a maintainer. Fork processing is enabled. The Renovate installation needs access to this fork and reads its configuration on the default branch.

[Renovate verification](../.github/workflows/renovate-ci.yml) runs the strict configuration validator. Bot PRs wait for the owner to [request checks on the reviewed revision](contribute.md#owner-controlled-pr-checks) with a `ci:<full head SHA>` label. This starts Runner CI too. Same-repository Renovate updates also go through the shared `verify-dependency-update` action. Keep its file allowlist in sync with the paths a manager is expected to edit.

| Change | Review and verification |
| --- | --- |
| GitHub Actions and shared actions | Pin the full commit, review the referenced release or branch and run actionlint. Review the permissions of reusable workflows. |
| Bazel and Bazel modules | Review the version proposal and any [lockfile patch from Renovate verification](#bazel-lockfile-updates). |
| Compiler and container tools | Review the [CI base](../images/ci.Dockerfile) and [release tool checksums](../scripts/install-release-tools.sh) together with their versions. Renovate groups Linux base image updates and pins their digests. |
| npm dependencies | Refresh the lockfile and [regenerate hashFiles](../src/Misc/expressionFunc/hashFiles/README.md). Check wildcard and exclusion behavior with the packaged workflow tests. |
| Docker, Buildx and runner hooks | Renovate tracks all three releases and the digest-pinned Go builder in the [Dockerfile](../images/Dockerfile). [Build the Docker tools](../scripts/build-runner-tools.sh) from verified modules. Exercise jobs on a real Docker daemon and scan the final image. |
| Embedded Node.js | [The weekly check](../.github/workflows/node-upgrade.yml) compares the upstream Linux and Actions Alpine archives for the same Node 24 version. It uploads a reviewable patch when both are available. Run `python3 scripts/update_runner_node.py --write` locally to apply the pair, then rebuild and test both runtimes. |
| Rattle | Review the pinned source, compiler archive, compiler executable and bootstrap marker in [setup-toolchain.sh](../src/Runner.Rattle/setup-toolchain.sh). Update all related pins deliberately. Run the positive and negative proof checks and review every change to the foreign contracts. |
| Runner baseline | Review `src/runnerversion`, the [pinned C# source map](../src/Runner.Rattle/tests/proof_sources.py) and the source checkout in [Runner CI](../.github/workflows/build.yml) together. Inspect the changed upstream branches, then update the affected contracts, mutations and fixtures. |
| Workflow actions | Review the [action fixtures](../scripts/README.md) when updating workflow pins. Update the commit and archive SHA-256 together. For the official JavaScript actions, also check the expected package version. Keep the actions-commons reporting fixture aligned with the workflow revision. Run the [workflow suite](../scripts/check-runner-workflows.sh) with the packaged runner. |

The [Rattle bootstrap](../src/Runner.Rattle/setup-toolchain.sh) fetches a single commit with its complete tree. Each of its three source fetch attempts has a five-minute limit. This keeps checkout local after an interrupted connection. Both the compiler archive and the unpacked executable must match their pinned checksums. The [bootstrap tests](../scripts/test_runner_toolchain.py) exercise retries, failure and reuse with a local Git repository.

The [Docker tools build](../scripts/build-runner-tools.sh) takes the containerd tag and commit from the verified Docker archive and rejects a module with a different revision. Go authenticates both source releases and their dependencies against its checksum database. Keep the dependency floors for [x/net](https://pkg.go.dev/vuln/GO-2026-7051) and [go-archive](https://github.com/advisories/GHSA-hfg8-hc9c-6c3h) until the distributed binaries include the fixes. Check the complete image with the commons Syft and Grype gate before reverting to prebuilt releases.

Buildx 0.39.1 imports the old Docker module for automatic builder names. [GHSA-7cfq-22r6-qp73](https://github.com/advisories/GHSA-7cfq-22r6-qp73) lists no fixed release on that module path. The build switches this call to [BuildKit's ID generator](https://pkg.go.dev/github.com/moby/buildkit/identity#NewID). Unnamed builders get a `builder-` prefix and a random ID. Explicit names and the collision retry loop are unchanged. The build runs the upstream store tests and checks the linked modules. The [image smoke test](../scripts/check-runner-image.sh) creates two unnamed builders and one named builder without contacting a daemon. Remove the source edit once upstream drops the old import.

When reproducing the [commons scan](https://github.com/javaDevJT/actions-commons/blob/fa71b1ea17b5da6344f7ef6d33a32a3f0c83d591/actions/scan-runner-image/action.yml), set `SYFT_GOLANG_CAPTURE_SYMBOLS=all` before generating the Syft JSON inventory from the image archive. Inspect the linked symbols when reviewing a module match. Keep the Grype severity threshold unchanged.

### Bazel lockfile updates

Renovate still proposes changes to [`.bazelversion`](../src/Runner.Rattle/.bazelversion) and [`MODULE.bazel`](../src/Runner.Rattle/MODULE.bazel). The `bazelisk` and `bazel-module` managers [skip artifact generation](https://docs.renovatebot.com/configuration-options/#skipartifactsupdate) because running `bazel mod deps` in the bot requires [administrator permission](https://docs.renovatebot.com/self-hosted-configuration/#allowedunsafeexecutions).

On changes to Bazel inputs, the toolchain or this verification setup, [Renovate verification](../.github/workflows/renovate-ci.yml) runs [`src/dev.sh update-lockfile`](../src/dev.sh) in the [private build environment](../images/ci.Dockerfile). This uses the build's Bazel version and local Rattle module override. An owner dispatch always checks the lockfile.

If the [committed lockfile](../src/Runner.Rattle/MODULE.bazel.lock) differs, the check fails and uploads `bazel-lockfile-<commit>-<attempt>` for seven days. CI has read-only repository access. To update the PR, download the artifact for the reviewed commit and extract `bazel-lockfile.patch` outside the checkout. From that commit at the repository root, review and apply the change.

```sh
git apply --check /path/to/bazel-lockfile.patch
git apply /path/to/bazel-lockfile.patch
git diff -- src/Runner.Rattle/MODULE.bazel.lock
```

Commit the lockfile with the dependency change. For a bot PR, review the new head and [request checks again](contribute.md#owner-controlled-pr-checks) using its full commit ID.

## Publish a tested build

After the reviewed commit reaches `javaDevJT/runner` on `main`, start **Runner CI** on that branch with **publish** enabled. Normal pushes and pull requests only verify builds. The [release workflow](../.github/workflows/release.yml) consumes artifacts by ID from the same run. Check the version, source commit, package SHA-256, proof assumptions and image scan before publishing. A version tag must be unused.

The release job verifies the downloaded archive and image, attests the release files and image digest, publishes a GitHub release and promotes the GHCR image. Its build receipt records the source and digest. Verify the checksums from the release directory with `sha256sum --check SHA256SUMS`. Run `gh attestation verify actions-runner-linux-x64-VERSION.tar.gz --repo javaDevJT/runner` to verify provenance. Use the immutable image digest for deployment.

The [Quarterback publisher](../.github/workflows/quarterback-build-receipt.yml) uses the pinned portable helper from the website repository. It runs only with `QB_RECEIPT_PUBLISHING_ENABLED=true` and a successful image publisher job. Configure the trusted workflow ID, registered repository UUID, publisher identity, instance URL, security checks, image targets and signing secrets in Quarterback before opting in. The target is `ghcr.io/javadevjt/runner` and the publisher job is `Release the verified candidate / Publish verified runner image to GHCR`.

For rollback keep the previous archive, configuration backup and image digest. Follow the [runner migration procedure](runner-rattle.md#move-an-existing-runner) to avoid two listeners using a shared registration.
