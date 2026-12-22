#!/usr/bin/env bash
set -euo pipefail

# Mutate only a disposable copy. An ordinary build error must not count as
# evidence that a proof rejected a regression.
bazel=$1
shift
options=("$@")
scratch=$(mktemp -d ./proof_negative_XXXXXXXX)
trap 'rm -rf -- "$scratch"' EXIT
cp -R policy/. "$scratch/"

reject_regression() {
    local function_name=$1 clause=$2 original=$3 mutation=$4
    # The compiler sometimes names a single unsolved goal "returns".
    # In that case also require the exact proposition in its diagnostic.
    local expected=${5:-"$function_name-returns-clause-$clause"}
    python3 - "$scratch/src/lib.rt" "$original" "$mutation" <<'PY'
from pathlib import Path
import sys

source = Path("policy/src/lib.rt").read_text()
if source.count(sys.argv[2]) != 1:
    raise SystemExit("Update the proof negative control alongside the policy")
Path(sys.argv[1]).write_text(source.replace(sys.argv[2], sys.argv[3]))
PY
    if "$bazel" build "${options[@]}" "//${scratch#./}:policy" > "$scratch/build.log" 2>&1; then
        echo "The proof accepted the regression in $function_name" >&2
        exit 1
    fi
    if ! grep -Fq "error: \`$function_name\` has goals" "$scratch/build.log" ||
       ! grep -Fq "$expected" "$scratch/build.log"; then
        cat "$scratch/build.log" >&2
        exit 1
    fi
    echo "Proof negative control passed. The $function_name regression violates $clause."
}

reject_regression http_status value "u16::from(b - b'0') * 10" "u16::from(b - b'0') * 9" \
    'result + 5328 ≡ 100 * a + 10 * b + c⟧ where'
reject_regression successful sound 'status >= 200 && status < 300' 'status >= 200 && status <= 300'
reject_regression transient allowed '408 | 429 | 500' '401 | 408 | 429 | 500'
reject_regression retry_session_with_primary denied '401 | 403)' '401 | 403 | 409)'
reject_regression timeout_seconds overflow '        None' '        Some(0)'
reject_regression can_start capacity '    active < limit' '    active <= limit'
reject_regression unhandled_exit propagate 'continued || canceled' 'continued || canceled || status == 1'
reject_regression may_terminate tracked '    pid > 1 && marked' '    pid > 1 && (marked || pid == 42)'
