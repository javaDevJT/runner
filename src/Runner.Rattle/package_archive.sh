#!/usr/bin/env bash
# The staging directory can live on a different mount from Bazel's output.
set -euo pipefail
stage=$1
archive=$2

archive_space() {
    df -B1 --output=size,avail,itotal,iavail,target -- "$stage" "$(dirname -- "$archive")" >&2 || true
}

archive_space
if tar --sort=name --owner=0 --group=0 --numeric-owner --mtime=@0 -cf - -C "$stage" . \
    | gzip -n > "$archive"; then
    exit 0
else
    status=("${PIPESTATUS[@]}")
    printf 'Runner archive failed (tar %d, gzip %d)\n' "${status[@]}" >&2
    archive_space
    # Preserve pipefail semantics, including a broken pipe after a write error.
    if ((status[1])); then exit "${status[1]}"; fi
    exit "${status[0]}"
fi
