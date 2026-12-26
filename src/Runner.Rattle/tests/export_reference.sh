#!/usr/bin/env bash
# Export the exact upstream implementation used to review the Linux contracts.
# No binaries, tests or third-party packages are needed to read these sources.
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd -P)"
upstream=55f52e57985ab40b2bce0e5747564787525abaae
if ! git -C "$root" merge-base --is-ancestor "$upstream" HEAD; then
    echo "Missing upstream commit $upstream. Fetch its history or set RUNNER_UPSTREAM_ROOT to its exported tree." >&2
    exit 1
fi
git -C "$root" archive "$upstream" 'src/Runner.*' src/Sdk src/Misc/layoutbin/checkScripts
