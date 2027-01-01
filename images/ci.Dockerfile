# The private worker supplies BuildKit over TLS. Keep the compiler, Bazel
# server, test keys and scratch directories inside this per-job build.
FROM ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09 AS toolchain
SHELL ["/bin/bash", "-euo", "pipefail", "-c"]
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        build-essential ca-certificates curl file git libatomic1 libcurl4-openssl-dev libicu74 openssl python3 unzip xz-utils zstd \
    && rm -rf /var/lib/apt/lists/*

ARG BAZELISK_VERSION=1.31.0
ARG BAZELISK_SHA256=37c6c243a5a0d2cb6a16a74012c108c47ae9eb5c0455251881e66e7f393a4ce1
RUN curl --fail --location --retry 3 --proto '=https' --silent --show-error \
        "https://github.com/bazelbuild/bazelisk/releases/download/v${BAZELISK_VERSION}/bazelisk-linux-amd64" \
        -o /usr/local/bin/bazelisk \
    && printf '%s  %s\n' "$BAZELISK_SHA256" /usr/local/bin/bazelisk | sha256sum --check \
    && chmod 755 /usr/local/bin/bazelisk
USER ubuntu
ENV HOME=/home/ubuntu RUNNER_BUILD_JOBS=2 RUNNER_BUILD_MEMORY_MB=9500
RUN mkdir /home/ubuntu/runner
WORKDIR /home/ubuntu/runner

FROM toolchain AS sources
ARG RUNNER_SOURCE_COMMIT
COPY --chown=ubuntu:ubuntu . ./src/

# Resolve with the same Bazelisk, .bazelversion and local Rattle override as
# the build. No checkout credentials or host environment enter this stage.
FROM sources AS resolve-lockfile
RUN ./src/dev.sh update-lockfile

FROM scratch AS bazel-lockfile
COPY --from=resolve-lockfile /home/ubuntu/runner/src/Runner.Rattle/MODULE.bazel.lock /MODULE.bazel.lock

# Each worker starts with the same sources. Mutation workers never build or
# export a candidate, and only the positive proofs need the original C# tree.
FROM sources AS mutations
ARG SHARD_INDEX
ARG SHARD_COUNT
ARG PROOF_SCOPE
ARG EXPECTED_REPORT
# Reuse prerequisites across both suites. Clear the outputs before BuildKit
# snapshots the stage and report available space even on a failed check.
RUN storage() { df -B1 --output=size,avail,itotal,iavail,target -- . "$HOME" /tmp; } \
    && trap storage EXIT \
    && storage \
    && report="$(mktemp -d)" \
    && RUNNER_BUILD_JOBS=3 ./src/dev.sh prove-negative Release linux-x64 "${SHARD_INDEX}" "${SHARD_COUNT}" "${PROOF_SCOPE:?}" "$report" \
    && actual="${SHARD_COUNT}:$(cat "$report/production"):$(cat "$report/protocol")" \
    && echo "Verified mutation counts $actual (expected ${EXPECTED_REPORT:?})" \
    && test "$actual" = "$EXPECTED_REPORT" \
    && storage \
    && (cd src/Runner.Rattle && bazelisk clean --noasync)

FROM sources AS verify
ARG PROOF_SCOPE=full
ARG COMPARE_OPTIMIZER=false
COPY --from=runner-docs --chown=ubuntu:ubuntu /runner-github-protocol.md ./docs/runner-github-protocol.md
COPY --from=runner-scripts --chown=ubuntu:ubuntu /runner_fixture.py ./scripts/runner_fixture.py
COPY --from=runner-scripts --chown=ubuntu:ubuntu /runner_console.py ./scripts/runner_console.py
COPY --from=runner-scripts --chown=ubuntu:ubuntu /benchmark-runner-job.py ./scripts/benchmark-runner-job.py
COPY --from=runner-scripts --chown=ubuntu:ubuntu /check-runner-large-logs.py ./scripts/check-runner-large-logs.py
# Prove the protocol here, then clean before test builds and verifies the
# runner. Keep that build for package and export only _package.
RUN --mount=type=bind,from=runner-reference,target=/reference \
    storage() { df -B1 --output=size,avail,itotal,iavail,target -- . "$HOME" /tmp; } \
    && trap storage EXIT \
    && (cd src/Runner.Rattle/tests && python3 -B -c 'import action_manifest_smoke, action_resolution_smoke, legacy_protocol_smoke') \
    && ./src/Runner.Rattle/tests/linux.sh \
    && RUNNER_UPSTREAM_ROOT=/reference ./src/dev.sh prove-protocol Release linux-x64 "${PROOF_SCOPE:?}" \
    && storage \
    && (cd src/Runner.Rattle && bazelisk clean --noasync) \
    && storage \
    && ./src/dev.sh test Release \
    && ./src/dev.sh package Release \
    && if [[ "$COMPARE_OPTIMIZER" == true ]]; then ./src/dev.sh compare-optimizer Release; else test "$COMPARE_OPTIMIZER" = false; fi \
    && (cd src/Runner.Rattle && bazelisk clean --noasync) \
    && cd _package \
    && sha256sum --check SHA256SUMS

FROM scratch AS candidate
COPY --from=verify /home/ubuntu/runner/_package/ /
