#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

# Pin the lint executable and check the downloaded release before running it.
version=1.7.12
sha256=8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
curl --fail --location --silent --show-error --retry 3 --proto '=https' \
    "https://github.com/rhysd/actionlint/releases/download/v$version/actionlint_${version}_linux_amd64.tar.gz" \
    -o "$scratch/actionlint.tar.gz"
printf '%s  %s\n' "$sha256" "$scratch/actionlint.tar.gz" | sha256sum --check
tar -xzf "$scratch/actionlint.tar.gz" -C "$scratch" actionlint
"$scratch/actionlint" .github/workflows/*.yml
