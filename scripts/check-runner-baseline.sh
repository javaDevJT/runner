#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
readonly version=2.339.0
readonly sha256=f0838d46be1acab720e7d01fdb60ff7b3b5b6c763c3de9d045aadfcbbb4a1599
asset="actions-runner-linux-x64-${version}.tar.gz"
if [[ $(cat src/runnerversion) != "$version" ]]; then
    echo "Update the reference version and SHA-256 with src/runnerversion" >&2
    exit 1
fi
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
mkdir "$scratch"/{original,rattle}
if [[ -n ${RUNNER_REFERENCE_ARCHIVE:-} ]]; then
    reference=$RUNNER_REFERENCE_ARCHIVE
else
    reference=$scratch/reference.tar.gz
    curl --fail --location --silent --show-error --retry 3 --proto '=https' \
        "https://github.com/actions/runner/releases/download/v$version/$asset" -o "$reference"
fi
printf '%s  %s\n' "$sha256" "$reference" | sha256sum --check --status
tar -xzf "$reference" -C "$scratch/original"
tar -xzf "${RUNNER_PACKAGE_DIR:-_package}/$asset" -C "$scratch/rattle"
test "$(cat "$scratch/rattle/.runner-package")" = rattle-linux-x64
export NODE="$scratch/rattle/externals/node24/bin/node"
listeners=(--baseline "$scratch/original/bin/Runner.Listener" --rattle "$scratch/rattle/bin/Runner.Listener")
if (( $# )); then
    python3 scripts/check-runner-parity.py "${listeners[@]}" "$@"
    exit 0
fi

run_baseline() {
    local action
    for action in parity checkout setup-node cache artifact commons processes summaries live-logs mask-hints large-logs subjects monitor; do
        python3 "scripts/check-runner-$action.py" "${listeners[@]}" || return "$?"
    done
}

run_baseline | tee "$scratch/parity.jsonl"
summary=$(python3 scripts/runner_baseline.py "$scratch/parity.jsonl")
printf '%s\n' "$summary" >&2
if [[ -n ${GITHUB_STEP_SUMMARY:-} ]]; then
    printf '%s\n' "$summary" >> "$GITHUB_STEP_SUMMARY"
fi
