#!/usr/bin/env bash
set -euo pipefail

usage() {
    echo "Usage: $0 RATTLE_LINUX_X64_TARBALL [LOCAL_IMAGE_TAG]" >&2
    exit 2
}

[[ $# -ge 1 && $# -le 2 ]] || usage
archive=$(realpath -- "$1")
image_tag=${2:-runner-rattle:local-check}
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
[[ -f $archive && -r $archive ]] || { echo "runner archive is not a readable file: $archive" >&2; exit 2; }
command -v docker >/dev/null || { echo "docker is required to build the local image" >&2; exit 2; }

# The caller owns the local Docker daemon and tag. This script builds and tests
# that tag without pushing it or changing the supplied package archive.
docker info >/dev/null
context=$(mktemp -d "${TMPDIR:-/tmp}/runner-image-check.XXXXXXXX")
trap 'rm -rf -- "$context"' EXIT
install -m 644 -- "$script_dir/../images/Dockerfile" "$context/Dockerfile"
install -m 644 -- "$archive" "$context/runner.tar.gz"

docker build \
    --platform linux/amd64 \
    --build-arg TARGETOS=linux \
    --build-arg TARGETARCH=amd64 \
    --tag "$image_tag" \
    --file "$context/Dockerfile" \
    "$context"

image_metadata=$(docker image inspect --format '{{.Os}}/{{.Architecture}} {{.Config.User}}' "$image_tag")
[[ $image_metadata == 'linux/amd64 runner' ]] || {
    echo "unexpected image platform or default user for $image_tag: $image_metadata" >&2
    exit 1
}
layer_count=$(docker image inspect --format '{{len .RootFS.Layers}}' "$image_tag")
[[ $layer_count =~ ^[0-9]+$ && $layer_count -gt 0 ]] || {
    echo "image has no filesystem layers: $image_tag" >&2
    exit 1
}

docker run --rm --platform linux/amd64 --entrypoint /bin/bash "$image_tag" -euc '
    test "$(id -u)" = 1001
    test "$(id -un)" = runner
    case " $(id -G) " in *" 123 "*) ;; *) echo "runner is missing docker group 123" >&2; exit 1 ;; esac
    test -w /home/runner
    for path in \
        bin/Runner.Listener run.sh config.sh svc.sh \
        externals/node24/bin/node externals/node24_alpine/bin/node \
        k8s/index.js k8s-novolume/index.js; do
        test -s "$path"
    done
    for path in runner.tar.gz docker docker-buildx buildx-checksums.txt buildx-checksum \
        docker-*.tgz docker-*.tgz.sha256 actions-runner-hooks-*.zip*; do
        test ! -e "$path"
    done
    test -x bin/Runner.Listener
    test -x run.sh
    test -x config.sh
    test -x svc.sh
    test -x externals/node24/bin/node
    test -x externals/node24_alpine/bin/node
    test -x /usr/bin/docker
    test -x /usr/local/lib/docker/cli-plugins/docker-buildx
    ./bin/Runner.Listener --version >/dev/null
    ./externals/node24/bin/node --version >/dev/null
    ./externals/node24_alpine/bin/node --version >/dev/null
    docker --version
    docker buildx version
    git --version
    jq --version
    sudo -n true
'

printf 'Verified local image: %s\n' "$image_tag"
