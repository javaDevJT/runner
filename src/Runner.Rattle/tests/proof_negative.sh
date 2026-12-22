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
       ! grep -Fq "$function_name-returns-clause-$clause" "$scratch/build.log"; then
        cat "$scratch/build.log" >&2
        exit 1
    fi
    echo "Proof negative control passed. The $function_name regression violates $clause."
}

reject_regression successful sound 'status >= 200 && status < 300' 'status >= 200 && status <= 300'
reject_regression can_start capacity '    active < limit' '    active <= limit'
reject_regression unhandled_exit propagate 'continued || canceled' 'continued || canceled || status == 1'
reject_regression may_terminate tracked '    pid > 1 && marked' '    pid > 1 && (marked || pid == 42)'
