#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
"${CC:-cc}" -std=c11 -Wall -Wextra -Wpedantic -Werror -Wmissing-prototypes \
    -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all \
    -O1 -g process.c http_process.c tests/linux_test.c -o "$scratch/linux_test"
"$scratch/linux_test"
