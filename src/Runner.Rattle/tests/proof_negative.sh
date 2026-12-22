#!/usr/bin/env bash
set -euo pipefail

# A failed compiler invocation only counts if the unchanged postcondition
# rejects our deliberate HTTP 300 regression. Never edit production sources.
bazel=$1
shift
scratch=$(mktemp -d ./proof_negative_XXXXXXXX)
trap 'rm -rf -- "$scratch"' EXIT
cp -R policy/. "$scratch/"
python3 - "$scratch/src/lib.rt" <<'PY'
import sys
from pathlib import Path

path = Path(sys.argv[1])
source = path.read_text()
condition = "status >= 200 && status < 300"
if source.count(condition) != 1:
    raise SystemExit("Update the proof negative control alongside the HTTP policy")
path.write_text(source.replace(condition, "status >= 200 && status <= 300"))
PY
if "$bazel" build "$@" "//${scratch#./}:policy" > "$scratch/build.log" 2>&1; then
    echo "The proof accepted an HTTP redirect as a successful response" >&2
    exit 1
fi
if ! grep -Fq 'error: `successful` has goals' "$scratch/build.log" ||
   ! grep -Fq 'successful-returns-clause-sound' "$scratch/build.log"; then
    cat "$scratch/build.log" >&2
    exit 1
fi
echo 'Proof negative control passed. Accepting HTTP 300 violates the success contract.'
