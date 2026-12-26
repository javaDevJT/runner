#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

package=${RUNNER_PACKAGE_DIR:-_package}
version=$(< src/runnerversion)
asset="actions-runner-linux-x64-${version}.tar.gz"
if ! scratch=$(mktemp -d 2>/dev/null); then
    printf '%s\n' 'runner workflow smoke checks failed (temporary workspace unavailable)' >&2
    exit 1
fi
trap 'rm -rf -- "$scratch"' EXIT
if [[ -x "$package/bin/Runner.Listener" ]]; then
    candidate=$package
elif [[ -f "$package/$asset" ]]; then
    if [[ ! -f "$package/SHA256SUMS" ]] \
            || ! (cd -- "$package" && sha256sum --check --status SHA256SUMS) 2>/dev/null; then
        printf '%s\n' 'runner workflow smoke checks failed (candidate package checksum failed)' >&2
        exit 1
    fi
    mkdir "$scratch/package"
    if ! tar -xzf "$package/$asset" -C "$scratch/package" 2>/dev/null; then
        printf '%s\n' 'runner workflow smoke checks failed (candidate package is invalid)' >&2
        exit 1
    fi
    candidate="$scratch/package"
else
    printf '%s\n' 'runner workflow smoke checks failed (candidate package missing)' >&2
    exit 1
fi
listener="$candidate/bin/Runner.Listener"
node="$candidate/externals/node24/bin/node"
if [[ ! -x "$listener" || ! -x "$node" || ! -f "$candidate/.runner-package" ]] \
        || [[ $(< "$candidate/.runner-package") != rattle-linux-x64 ]]; then
    printf '%s\n' 'runner workflow smoke checks failed (candidate package is not Rattle)' >&2
    exit 1
fi
export NODE="$node"

reports="$scratch/reports.jsonl"
: > "$reports"
for suite in parity checkout setup-node setup-uv cache artifact commons security-prepare security-scan gitleaks trivy github-script docker-metadata compose processes summaries live-logs mask-hints large-logs subjects monitor; do
    printf 'Checking packaged workflows (%s)\n' "$suite" >&2
    if ! python3 "scripts/check-runner-$suite.py" --rattle "$listener" > "$scratch/$suite.jsonl" 2> "$scratch/$suite.stderr"; then
        # A traceback may include fixture secrets. Report only the line number
        # of the last call in this suite, even when the error came from a child.
        line=$(LC_ALL=C sed -nE 's@^  File "([^"]*/)?check-runner-'"$suite"'[.]py", line ([1-9][0-9]{0,4}), in .+$@\2@p' \
            "$scratch/$suite.stderr" | tail -n 1)
        printf 'runner workflow smoke check failed (%s%s)\n' "$suite" "${line:+, line $line}" >&2
        exit 1
    fi
    cat -- "$scratch/$suite.jsonl" >> "$reports"
done

if ! python3 scripts/runner_baseline.py "$reports" > "$scratch/validated.jsonl" 2> "$scratch/inventory.stderr"; then
    printf '%s\n' 'runner workflow report inventory validation failed' >&2
    exit 1
fi
printf 'Verified %d packaged workflow reports\n' "$(wc -l < "$scratch/validated.jsonl")" >&2
cat -- "$scratch/validated.jsonl"
