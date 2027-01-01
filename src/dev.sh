#!/usr/bin/env bash
set -euo pipefail

src_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
repo_dir="$(dirname -- "${src_dir}")"
runner_dir="${src_dir}/Runner.Rattle"
operation="${1-}"
configuration="${2-Debug}"
runtime="${3-linux-x64}"

check_sources=false
case "${operation}" in
    benchmark)
        # Arguments after the operation belong to the loopback harness.
        shift
        configuration=Release
        runtime=linux-x64
        ;;
    prove|prove-positive|prove-protocol) check_sources=true ;;
    prove-negative)
        if [[ $# != 5 && $# != 7 ]]; then
            printf 'Usage: %s prove-negative {Debug|Release} linux-x64 INDEX COUNT\n' "$0" >&2
            exit 2
        fi
        ;;
    compare-optimizer)
        if [[ "${configuration}" != Release ]]; then
            printf 'The optimizer comparison requires Release.\n' >&2
            exit 2
        fi
        ;;
    build|b|layout|l|package|p|test|t|update-lockfile) ;;
    *)
        printf 'Usage: %s {prove|prove-positive|prove-protocol|build|layout|package|test} [Debug|Release] [linux-x64]\n' "$0" >&2
        printf '       %s prove-negative {Debug|Release} linux-x64 INDEX COUNT\n' "$0" >&2
        printf '       %s compare-optimizer Release\n' "$0" >&2
        printf '       %s benchmark --baseline /path/to/bin/Runner.Listener [benchmark options]\n' "$0" >&2
        printf '       %s update-lockfile\n' "$0" >&2
        exit 2
        ;;
esac

if [[ "${runtime}" != linux-x64 || "$(uname -s)" != Linux || "$(uname -m)" != x86_64 ]]; then
    printf 'The Rattle runner requires Linux x64.\n' >&2
    exit 2
fi

case "${configuration}" in
    Debug) mode=dbg ;;
    Release) mode=opt ;;
    *) printf 'Unsupported build configuration %s\n' "${configuration}" >&2; exit 2 ;;
esac

if [[ -n "${BAZEL-}" ]]; then
    bazel="$(command -v -- "${BAZEL}")"
elif command -v bazelisk >/dev/null 2>&1; then
    bazel="$(command -v bazelisk)"
elif command -v bazel >/dev/null 2>&1; then
    bazel="$(command -v bazel)"
else
    printf 'Install Bazelisk or set BAZEL to the Bazel executable.\n' >&2
    exit 2
fi

if [[ -z "${RATTLE_DIR-}" ]]; then
    RATTLE_DIR="$(bash "${runner_dir}/setup-toolchain.sh" "${repo_dir}/_downloads/rattle-toolchain-3237c1496")"
fi
RATTLE_DIR="$(cd -- "${RATTLE_DIR}" && pwd -P)"
if [[ ! -f "${RATTLE_DIR}/MODULE.bazel" || ! -x "${RATTLE_DIR}/build/rattle" ]]; then
    printf 'RATTLE_DIR must name a bootstrapped Rattle module.\n' >&2
    exit 2
fi

if [[ "${check_sources}" == true && -n "${RUNNER_UPSTREAM_ROOT-}" ]]; then
    reference="$(cd -- "${RUNNER_UPSTREAM_ROOT}" && pwd -P)"
fi
cd -- "${runner_dir}"
# Docker builds receive the exact checkout revision as a build argument.
source_commit="${RUNNER_SOURCE_COMMIT:-$(git -C "${repo_dir}" rev-parse --verify HEAD 2>/dev/null || printf unknown)}"
module_options=("--override_module=rattle=${RATTLE_DIR}" "--repo_env=RUNNER_SOURCE_COMMIT=${source_commit}")
if [[ "${operation}" == update-lockfile ]]; then
    exec "${bazel}" --batch mod deps --lockfile_mode=update "${module_options[@]}"
fi
bazel_options=(-c "${mode}" "${module_options[@]}")
# The core and standard library proofs can each use several GiB. Limit
# concurrent actions on hosted runners while allowing parallel proof tactics.
build_options=("--jobs=${RUNNER_BUILD_JOBS:-3}" "--local_resources=memory=${RUNNER_BUILD_MEMORY_MB:-9500}")
if [[ -n "${RUNNER_BAZEL_CACHE-}" ]]; then
    build_options+=("--disk_cache=${RUNNER_BAZEL_CACHE}")
fi
if [[ "${operation}" == benchmark ]]; then
    printf 'Local fixture only. Development objects have no proof verdict.\n' >&2
    "${bazel}" build "${bazel_options[@]}" "${build_options[@]}" :benchmark_layout
    output="$("${bazel}" info "${bazel_options[@]}" bazel-bin)"
    cd -- "${repo_dir}"
    export NODE="${output}/benchmark/externals/node24/bin/node"
    exec python3 -BES scripts/benchmark-runner-job.py --paired \
        "$@" --rattle "${output}/benchmark/bin/Runner.Listener"
fi
if [[ "${check_sources}" == true ]]; then
    if [[ -z "${RUNNER_UPSTREAM_ROOT-}" ]]; then
        reference="$(mktemp -d)"
        trap 'rm -rf -- "${reference}"' EXIT
        bash tests/export_reference.sh | tar -x -C "${reference}"
    fi
    python3 -m unittest discover -s tests -p 'test_proof_*.py'
    python3 tests/proof_inventory.py
    python3 -B tests/proof_sources.py --upstream-root "${reference}"
    python3 -B github_protocol/check.py --upstream-root "${reference}" --require-production-coverage
    python3 -B github_protocol/test_check.py
    # CI discards the protocol outputs before proving the runner with its tests.
    if [[ "${operation}" == prove-protocol ]]; then
        targets=(//github_protocol/...)
        if [[ "${4-full}" != full ]]; then
            # Check the producer's exit code before interpreting an empty list.
            labels="$(python3 -B tests/proof_impact.py targets "$4")"
            read -r -a targets <<< "$labels"
        fi
        if (( ${#targets[@]} )); then
            "${bazel}" build "${bazel_options[@]}" "${build_options[@]}" "${targets[@]}"
        else
            printf 'No affected protocol proof targets.\n'
        fi
        exit 0
    fi
    # Request the runner target directly. A cached verified_listener can skip
    # materializing its inputs, including the verdict shipped with the release.
    "${bazel}" build "${bazel_options[@]}" "${build_options[@]}" :runner :verified_listener //github_protocol/...
    output="$("${bazel}" info "${bazel_options[@]}" bazel-bin)"
    cat "${output}/runner.verdict.axioms"
    if [[ "${operation}" == prove-positive ]]; then
        exit 0
    fi
fi
if [[ "${operation}" == prove || "${operation}" == prove-negative ]]; then
    # Only the explicit matrix command may narrow the local proof suite.
    shard=()
    if [[ "${operation}" == prove-negative ]]; then
        shard=(--shard "$4" "$5")
        if [[ $# == 7 ]]; then
            shard+=(--scope "$6" --report "$7")
        fi
    fi
    python3 tests/proof_negative.py "${shard[@]}" "${bazel}" "${bazel_options[@]}" "${build_options[@]}"
    python3 -B github_protocol/negative.py "${shard[@]}" "${bazel}" "${bazel_options[@]}" "${build_options[@]}"
    exit 0
fi
if [[ "${operation}" == build || "${operation}" == b ]]; then
    "${bazel}" build "${bazel_options[@]}" "${build_options[@]}" :verified_listener :hash_files_helper
    exit 0
fi

targets=(:runner :verified_listener :package_linux_x64)
if [[ "${operation}" == test || "${operation}" == t ]]; then
    "${bazel}" test "${bazel_options[@]}" "${build_options[@]}" --test_output=errors :runner_test
    targets+=(:benchmark_layout)
fi
"${bazel}" build "${bazel_options[@]}" "${build_options[@]}" "${targets[@]}"
output="$("${bazel}" info "${bazel_options[@]}" bazel-bin)"
archive="${output}/actions-runner-rattle-linux-x64.tar.gz"
case "${operation}" in
    compare-optimizer)
        # Preserve the tested package before Bazel switches configurations.
        # Only the control's verdict uses the development optimization budget.
        stage="$(mktemp -d)"
        trap 'rm -rf -- "${stage}"' EXIT
        mkdir "${stage}/release"
        tar -xzf "${archive}" -C "${stage}/release"
        # The JIT fixture exports its temporary key with Node before timing
        # each job. Use the same packaged runtime for both builds.
        node="${stage}/release/externals/node24/bin/node"
        if [[ ! -x "${node}" ]]; then
            printf 'Optimizer comparison requires the packaged Node 24 executable.\n' >&2
            exit 1
        fi
        cp -a "${stage}/release" "${stage}/control"
        control_options=("${bazel_options[@]}" --define=runner_optimizer=control)
        "${bazel}" build "${control_options[@]}" "${build_options[@]}" :runner :verified_listener
        control_output="$("${bazel}" info "${control_options[@]}" bazel-bin)"
        cmp foreign-contracts.txt "${control_output}/runner.verdict.axioms"
        for name in Runner.Listener Runner.Worker; do
            install -m 755 "${control_output}/verified/Runner.Listener" "${stage}/control/bin/${name}"
        done
        for variant in control release; do
            bin="${stage}/${variant}/bin"
            cmp "${bin}/Runner.Listener" "${bin}/Runner.Worker"
            test "$("${bin}/Runner.Listener" --commit)" = "${source_commit}"
            printf 'Optimizer %s listener size %s bytes\n' "${variant}" "$(stat -c %s "${bin}/Runner.Listener")"
        done
        if cmp -s "${stage}/control/bin/Runner.Listener" "${stage}/release/bin/Runner.Listener"; then
            printf 'Optimizer control and Release executables are identical.\n' >&2
            exit 1
        fi
        NODE="${node}" python3 -Bu "${repo_dir}/scripts/benchmark-runner-job.py" --compare-optimizer \
            --baseline "${stage}/control/bin/Runner.Listener" --rattle "${stage}/release/bin/Runner.Listener" \
            --trials 6 --timeout 180
        ;;
    layout|l)
        layout="${RUNNER_LAYOUT_DIR:-${repo_dir}/_layout}"
        mkdir -p -- "${layout}"
        tar -xzf "${archive}" -C "${layout}"
        ;;
    package|p)
        version="$(cat "${src_dir}/runnerversion")"
        packages="${RUNNER_PACKAGE_DIR:-${repo_dir}/_package}"
        mkdir -p -- "${packages}"
        asset="actions-runner-linux-x64-${version}.tar.gz"
        pending="$(mktemp -d "${packages}/.${asset}.XXXXXX")"
        trap 'rm -rf -- "${pending}"' EXIT
        install -m 644 "${archive}" "${pending}/${asset}"
        install -m 644 "${output}/runner.verdict.axioms" "${pending}/runner.verdict.axioms"
        cmp foreign-contracts.txt "${pending}/runner.verdict.axioms"
        (cd -- "${pending}" && sha256sum "${asset}" runner.verdict.axioms > SHA256SUMS)
        chmod 644 "${pending}/SHA256SUMS"
        # Publish the manifest last, so a mixed set of outputs fails verification.
        for file in "${asset}" runner.verdict.axioms SHA256SUMS; do
            mv -fT -- "${pending}/${file}" "${packages}/${file}"
        done
        ;;
    test|t)
        stage="$(mktemp -d)"
        trap 'rm -rf -- "${stage}"' EXIT
        tar -xzf "${archive}" -C "${stage}"
        test "$(cat "${stage}/.runner-package")" = rattle-linux-x64
        listener="${stage}/bin/Runner.Listener"
        test -x "${stage}/bin/Runner.Worker"
        cmp "${listener}" "${stage}/bin/Runner.Worker"
        # Exercise the fast path before the package smoke tests modify the
        # installation. Gate on behavior only. Shared CI timing is noisy.
        for workload in masking mask-setup; do
            NODE="${stage}/externals/node24/bin/node" python3 -Bu "${repo_dir}/scripts/benchmark-runner-job.py" \
                --paired --baseline "${listener}" --rattle "${output}/benchmark/bin/Runner.Listener" \
                --workload "${workload}" --reporting --trials 2 --timeout 180
        done
        NODE="${stage}/externals/node24/bin/node" python3 -Bu "${repo_dir}/scripts/check-runner-large-logs.py" \
            --rattle "${listener}" --timeout 180
        version="$(cat "${src_dir}/runnerversion")"
        test "$("${listener}" --version)" = "${version}"
        test "$("${stage}/config.sh" --version)" = "${version}"
        test "$("${listener}" run --version)" = "${version}"
        test "$("${listener}" --commit)" = "${source_commit}"
        test "$("${stage}/config.sh" --commit)" = "${source_commit}"
        test "$("${stage}/run.sh" --commit)" = "${source_commit}"
        test "$("${listener}" configure --commit)" = "${source_commit}"
        "${listener}" warmup
        ln -s run.sh "${stage}/runner-link"
        test "$("${stage}/runner-link" --version)" = "${version}"
        for script in "${stage}/"*.sh; do bash -n "${script}"; done
        bash tests/smoke.sh "${listener}"
        python3 tests/configuration_smoke.py "${listener}"
        python3 -B tests/action_manifest_smoke.py "${listener}"
        python3 -B tests/action_resolution_smoke.py "${listener}"
        python3 tests/protocol_smoke.py "${listener}"
        python3 tests/legacy_protocol_smoke.py "${listener}"
        # Each case holds a running child until the next real 60-second renewal.
        python3 tests/legacy_protocol_smoke.py "${listener}" --renewal-loss-only
        ;;
esac
