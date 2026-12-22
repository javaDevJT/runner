#!/usr/bin/env bash
# Install only the two release executables into this job's temporary directory.
set -euo pipefail
: "${RUNNER_TEMP:?}" "${GITHUB_PATH:?}"
tools=$(mktemp -d "$RUNNER_TEMP/release-tools.XXXXXXXX")

install_tool() {
    local url=$1 digest=$2 member=$3 binary=$4
    curl --fail --silent --show-error --location --retry 3 --proto '=https' "$url" -o "$tools/archive"
    printf '%s  %s\n' "$digest" "$tools/archive" | sha256sum --check
    tar -xOzf "$tools/archive" "$member" > "$tools/$binary"
    chmod 755 "$tools/$binary"
}

install_tool 'https://github.com/cli/cli/releases/download/v2.108.0/gh_2.108.0_linux_amd64.tar.gz' \
    09e70fd99387e52be0194131aafbac111d3404970ccc0a936f77654bba5f691e \
    gh_2.108.0_linux_amd64/bin/gh gh
install_tool 'https://github.com/google/go-containerregistry/releases/download/v0.22.1/go-containerregistry_Linux_x86_64.tar.gz' \
    0ab7a1d6932a213aed964ce97666c3077fe691c8606413674a8b3e0b9ec4cda0 \
    crane crane
rm -- "$tools/archive"
"$tools/gh" --version
"$tools/crane" version
echo "$tools" >> "$GITHUB_PATH"
