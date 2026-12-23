#!/usr/bin/env bash
set -euo pipefail

readonly UPSTREAM_URL='https://github.com/anthropics/rattle.git'
readonly UPSTREAM_COMMIT='3237c1496bb7566637d2bacf51c67d8c984d4e56'
readonly RELEASE_TAG='build-3237c1496'
readonly ARCHIVE_NAME='rattle-3237c1496-x86_64-linux.tar.gz'
readonly ARCHIVE_URL="https://github.com/Abreto/rattle-prebuilt/releases/download/${RELEASE_TAG}/${ARCHIVE_NAME}"
readonly ARCHIVE_SHA256='5839afeabfed76712ef7ad3cb74ba0469b19f2681ea384dd570c9beedfcd43fc'
readonly RATTLE_SHA256='f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0'
printf -v TOOLCHAIN_MARKER 'runner-rattle-toolchain-v1\nupstream=%s\narchive-sha256=%s\nrattle-sha256=%s' \
    "$UPSTREAM_COMMIT" "$ARCHIVE_SHA256" "$RATTLE_SHA256"
readonly TOOLCHAIN_MARKER
printf -v PREBUILT_MARKER 'runner-rattle-prebuilt-v1\nrelease=%s\narchive-sha256=%s\nrattle-sha256=%s' \
    "$RELEASE_TAG" "$ARCHIVE_SHA256" "$RATTLE_SHA256"
readonly PREBUILT_MARKER

fail() {
    printf 'setup-toolchain: %s\n' "$*" >&2
    exit 1
}

marker_matches() {
    local path=$1 expected=$2
    [[ -f $path && ! -L $path ]] || return 1
    [[ $(cat -- "$path") == "$expected" ]]
}

verify_install() {
    local upstream="$1/upstream" module="$1/upstream/rattle"
    local build="$1/upstream/rattle/build" commit actual_sha remote

    [[ -d $upstream && ! -L $upstream ]] || fail "owned setup is missing its upstream checkout: $upstream"
    [[ -d $module && ! -L $module ]] || fail "owned setup is missing its Rattle module: $module"
    [[ -d $build && ! -L $build ]] || fail "owned setup is missing its prebuilt directory: $build"
    marker_matches "$build/.runner-rattle-prebuilt-owner" "$PREBUILT_MARKER" ||
        fail "prebuilt directory has a missing or unexpected ownership marker: $build"

    commit=$(git -C "$upstream" rev-parse --verify 'HEAD^{commit}' 2>/dev/null) ||
        fail "cannot verify the upstream checkout at $upstream"
    [[ $commit == "$UPSTREAM_COMMIT" ]] || fail "upstream checkout is at $commit, expected $UPSTREAM_COMMIT"
    remote=$(git -C "$upstream" remote get-url origin 2>/dev/null) ||
        fail "cannot verify the upstream repository URL at $upstream"
    [[ $remote == "$UPSTREAM_URL" ]] || fail "upstream checkout has an unexpected origin URL"

    [[ -x $build/rattle && ! -L $build/rattle ]] || fail 'prebuilt Rattle executable is missing or not executable'
    [[ -f $build/BUILD-INFO.txt && ! -L $build/BUILD-INFO.txt ]] || fail 'prebuilt BUILD-INFO.txt is missing'
    [[ -d $build/notices && ! -L $build/notices ]] || fail 'prebuilt notices directory is missing'
    actual_sha=$(sha256sum -- "$build/rattle")
    actual_sha=${actual_sha%% *}
    [[ $actual_sha == "$RATTLE_SHA256" ]] || fail 'prebuilt Rattle SHA-256 mismatch'
}

if [[ $# != 1 || -z ${1-} ]]; then
    fail 'usage: ./setup-toolchain.sh TOOLCHAIN_DIRECTORY'
fi

case $(uname -s) in
    Linux) ;;
    *) fail 'the pinned prebuilt compiler requires Linux x86-64 with AVX2' ;;
esac
[[ $(uname -m) == x86_64 ]] || fail 'the pinned prebuilt compiler requires Linux x86-64 with AVX2'
if [[ ! -r /proc/cpuinfo ]] || ! grep -qw avx2 /proc/cpuinfo; then
    fail 'the pinned prebuilt compiler requires an AVX2 CPU'
fi

for command_name in git curl tar sha256sum timeout; do
    command -v "$command_name" >/dev/null 2>&1 || fail "required command not found: $command_name"
done

requested=$1
case $requested in
    /*) raw_path=$requested ;;
    *) raw_path="$PWD/$requested" ;;
esac
target_parent=$(dirname -- "$raw_path")
target_name=$(basename -- "$raw_path")
case $target_name in
    ''|.|..) fail 'TOOLCHAIN_DIRECTORY must name a directory, not . or ..' ;;
esac
mkdir -p -- "$target_parent"
target_parent=$(cd -- "$target_parent" && pwd -P)
target="$target_parent/$target_name"
module="$target/upstream/rattle"

if [[ -e $target || -L $target ]]; then
    [[ -d $target && ! -L $target ]] || fail "refusing to replace a non-directory or symlink: $target"
    marker_matches "$target/.runner-rattle-toolchain-owner" "$TOOLCHAIN_MARKER" ||
        fail "refusing to use a directory not created by setup-toolchain: $target"
    verify_install "$target"
    printf '%s\n' "$module"
    exit 0
fi

stage=$(mktemp -d -- "$target_parent/.${target_name}.rattle-setup.XXXXXX")
cleanup() {
    if [[ -n ${stage-} && -d $stage ]]; then
        rm -rf -- "$stage"
    fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

upstream="$stage/upstream"
git init --quiet -- "$upstream"
git -C "$upstream" remote add origin "$UPSTREAM_URL"
# Fetch the pinned tree and all of its blobs together. A partial clone can
# defer a network failure to checkout, outside the retry loop.
for attempt in 1 2 3; do
    if timeout --kill-after=10s 5m git -C "$upstream" -c http.lowSpeedLimit=1024 -c http.lowSpeedTime=90 \
        fetch --quiet --no-tags --no-recurse-submodules --depth=1 origin "$UPSTREAM_COMMIT" >&2; then
        break
    fi
    (( attempt < 3 )) || fail 'failed to fetch the pinned Rattle source after three attempts'
    printf 'setup-toolchain: source fetch attempt %d failed, retrying\n' "$attempt" >&2
    sleep "$((attempt * 2))"
done
git -C "$upstream" checkout --detach "$UPSTREAM_COMMIT" >&2
commit=$(git -C "$upstream" rev-parse --verify 'HEAD^{commit}')
[[ $commit == "$UPSTREAM_COMMIT" ]] || fail "upstream checkout is at $commit, expected $UPSTREAM_COMMIT"

archive="$stage/$ARCHIVE_NAME"
curl --fail --location --proto '=https' --tlsv1.2 --silent --show-error \
    --connect-timeout 30 --max-time 300 --retry 2 --retry-connrefused \
    --output "$archive" "$ARCHIVE_URL"
printf '%s  %s\n' "$ARCHIVE_SHA256" "$archive" | sha256sum --check --status ||
    fail 'prebuilt archive SHA-256 mismatch'

extracted="$stage/prebuilt"
mkdir -- "$extracted"
tar --extract --gzip --file "$archive" --directory "$extracted"
[[ -x $extracted/rattle && ! -L $extracted/rattle ]] || fail 'archive does not contain an executable rattle'
[[ -f $extracted/BUILD-INFO.txt && ! -L $extracted/BUILD-INFO.txt ]] || fail 'archive does not contain BUILD-INFO.txt'
[[ -d $extracted/notices && ! -L $extracted/notices ]] || fail 'archive does not contain its notices directory'
actual_sha=$(sha256sum -- "$extracted/rattle")
actual_sha=${actual_sha%% *}
[[ $actual_sha == "$RATTLE_SHA256" ]] || fail 'prebuilt Rattle SHA-256 mismatch'

build="$upstream/rattle/build"
[[ ! -e $build && ! -L $build ]] || fail "refusing to replace an existing upstream build directory: $build"
mkdir -- "$build"
cp -a -- "$extracted/." "$build/"
printf '%s\n' "$PREBUILT_MARKER" > "$build/.runner-rattle-prebuilt-owner"
rm -rf -- "$extracted" "$archive"

printf '%s\n' "$TOOLCHAIN_MARKER" > "$stage/.runner-rattle-toolchain-owner"
verify_install "$stage"

mv -T -n -- "$stage" "$target"
if [[ -e $stage || -L $stage ]]; then
    fail "toolchain directory appeared during setup; refusing to replace it: $target"
fi
stage=''

printf '%s\n' "$module"
