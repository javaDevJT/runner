#!/usr/bin/env bash
# Build the engine helpers and Buildx with patched dependencies. Retain the
# Docker release's containerd revision so its daemon and CRI tools stay in sync.
set -euo pipefail
umask 022

docker_version=${1:?pass the Docker version}
buildx_version=${2:?pass the Buildx version}
output=${3:?pass a fresh output directory}
[[ $docker_version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ && $buildx_version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
[[ $(go env GOHOSTOS)/$(go env GOHOSTARCH) == linux/amd64 ]]
mkdir -- "$output"
output=$(realpath -- "$output")
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"

# Go authenticates the release modules and dependencies with its public
# checksum database. Keep caches private to this build and out of image layers.
export CGO_ENABLED=0 GOENV=off GOWORK=off GOTOOLCHAIN=local GOMAXPROCS=4
export GOPROXY=https://proxy.golang.org GOSUMDB=sum.golang.org
export GOCACHE="$work/cache" GOMODCACHE="$work/modules" GOFLAGS=-modcacherw
unset GOPRIVATE GONOSUMDB GONOPROXY

archive="docker-$docker_version.tgz"
url="https://download.docker.com/linux/static/stable/x86_64/$archive"
for item in '' .sha256; do
    curl --fail --location --silent --show-error --proto '=https' --retry 3 "$url$item" -o "$archive$item"
done
sha256sum --check "$archive.sha256"
tar -xzf "$archive"
read -r name package version revision < <(docker/containerd --version)
[[ $name == containerd && $package == github.com/containerd/containerd/v2 && $revision =~ ^[0-9a-f]{40}$ ]]
mkdir "$output/bin"
install -m 755 docker/* "$output/bin/"

# Keep higher dependency versions supplied by newer upstream releases.
require_at_least() {
    local dependency=$1 minimum=$2 current
    current=$(go mod edit -json | jq -r --arg module "$dependency" '.Require[] | select(.Path == $module) | .Version')
    if [[ -n $current ]] && dpkg --compare-versions "${current#v}" lt "${minimum#v}"; then
        go mod edit "-require=$dependency@$minimum"
    fi
}

build_release() (
    local module=$1 tag=$2 expected=${3-} source commit ldflags
    go mod download -json "$module@$tag" > source.json
    source=$(jq -er '.Dir' source.json)
    commit=$(jq -er '.Origin.Hash' source.json)
    [[ $commit =~ ^[0-9a-f]{40}$ && ( -z $expected || $expected == "$commit" ) ]]
    cp -R "$source" "src-$tag"
    cd "src-$tag"
    chmod u+w . go.mod go.sum
    require_at_least golang.org/x/net v0.64.0
    ldflags="-s -w -X $module/version.Version=$tag -X $module/version.Revision=$commit -X $module/version.Package=$module"
    if [[ $module == github.com/docker/buildx ]]; then
        require_at_least github.com/moby/go-archive v0.3.3
        go build -buildvcs=false -mod=mod -trimpath -ldflags "$ldflags" -o "$output/docker-buildx" ./cmd/buildx
    else
        local tags=urfave_cli_no_docs,osusergo,netgo,static_build
        go build -buildvcs=false -mod=mod -trimpath -ldflags "$ldflags" -tags "$tags" \
            -o "$output/bin/" ./cmd/containerd ./cmd/ctr
        go build -buildvcs=false -mod=readonly -trimpath -ldflags "$ldflags" -tags "$tags,no_grpc" \
            -o "$output/bin/" ./cmd/containerd-shim-runc-v2
    fi
    go mod verify
)

build_release "$package" "$version" "$revision"
build_release github.com/docker/buildx "v$buildx_version"
"$output/bin/containerd" --version
"$output/bin/ctr" --version
"$output/docker-buildx" version
