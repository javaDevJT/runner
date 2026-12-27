#!/usr/bin/env bash
set -euo pipefail

usage() {
    echo "Usage: $0 publish ARCHIVE IMAGE VERSION | promote IMAGE DIGEST" >&2
    exit 2
}

fail() {
    echo "$*" >&2
    exit 1
}

validate_image() {
    local image=$1
    [[ $image =~ ^ghcr\.io/[a-z0-9]+([._-][a-z0-9]+)*(/[a-z0-9]+([._-][a-z0-9]+)*)+$ ]] ||
        fail "image must be a lowercase GHCR repository without a tag: $image"
}

validate_digest() {
    [[ $1 =~ ^sha256:[a-f0-9]{64}$ ]] || fail "invalid image digest: $1"
}

command -v jq >/dev/null || fail "jq is required"
command -v tar >/dev/null || fail "tar is required"
command -v sha256sum >/dev/null || fail "sha256sum is required"
crane=${CRANE:-crane}
command -v "$crane" >/dev/null || fail "crane is required (or set CRANE to its path)"

[[ $# -ge 1 ]] || usage
operation=$1
shift

case $operation in
    publish)
        [[ $# -eq 3 ]] || usage
        archive=$1
        image=$2
        version=$3
        validate_image "$image"
        [[ $version =~ ^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$ ]] || fail "invalid image version tag: $version"
        [[ -f $archive && -r $archive ]] || fail "image archive is not a readable file: $archive"
        [[ -n ${GITHUB_OUTPUT:-} && -f $GITHUB_OUTPUT && -w $GITHUB_OUTPUT ]] ||
            fail "GITHUB_OUTPUT must name a writable file"

        archive_sha=$(sha256sum -- "$archive")
        archive_sha=${archive_sha%% *}
        [[ $archive_sha =~ ^[a-f0-9]{64}$ ]] || fail "could not hash image archive"
        if [[ -n ${IMAGE_SHA256:-} && $archive_sha != "$IMAGE_SHA256" ]]; then
            fail "image archive SHA-256 does not match IMAGE_SHA256"
        fi

        work_dir=$(mktemp -d "${RUNNER_TEMP:-${TMPDIR:-/tmp}}/publish-runner-image.XXXXXXXX")
        trap 'rm -rf -- "$work_dir"' EXIT
        if ! tar -xOf "$archive" manifest.json > "$work_dir/manifest.json"; then
            fail "image archive has no readable Docker manifest.json"
        fi
        jq -e 'type == "array" and length == 1 and
            (.[0].Config | type == "string" and length > 0) and
            (.[0].Layers | type == "array")' "$work_dir/manifest.json" >/dev/null ||
            fail "image archive must contain exactly one Docker image"
        config_path=$(jq -er '.[0].Config' "$work_dir/manifest.json")
        if [[ $config_path == /* || $config_path == *$'\n'* || $config_path == *$'\r'* ||
              "/$config_path/" == *"/../"* || "/$config_path/" == *"/./"* ]]; then
            fail "image archive has an unsafe config path"
        fi
        if ! tar -xOf "$archive" "$config_path" > "$work_dir/config.json"; then
            fail "image archive is missing its config: $config_path"
        fi
        jq -e '(.os == "linux") and (.architecture == "amd64") and
            (.rootfs.type == "layers") and
            (.rootfs.diff_ids | type == "array" and length > 0 and
                all(.[]; test("^sha256:[0-9a-f]{64}$")))' "$work_dir/config.json" >/dev/null ||
            fail "image archive config is not a valid Linux amd64 image"
        manifest_layers=$(jq -er '.[0].Layers | length' "$work_dir/manifest.json")
        config_layers=$(jq -er '.rootfs.diff_ids | length' "$work_dir/config.json")
        [[ $manifest_layers == "$config_layers" ]] || fail "image archive layer count does not match its config"
        config_sha=$(sha256sum -- "$work_dir/config.json")
        config_digest="sha256:${config_sha%% *}"

        tag=$image:$version
        "$crane" push "$archive" "$tag"
        digest=$("$crane" digest "$tag") || fail "could not read the pushed image digest"
        validate_digest "$digest"
        remote_manifest=$("$crane" manifest "$image@$digest") || fail "could not read the pushed image manifest"
        remote_config=$(jq -er '.config.digest | select(test("^sha256:[0-9a-f]{64}$"))' <<< "$remote_manifest") ||
            fail "registry returned an invalid image manifest"
        [[ $remote_config == "$config_digest" ]] ||
            fail "published image config $remote_config does not match local config $config_digest"
        remote_layers=$(jq -er '.layers | if type == "array" then length else error("missing layers") end' <<< "$remote_manifest") ||
            fail "registry returned an invalid image layer list"
        [[ $remote_layers == "$config_layers" ]] || fail "published image layer count does not match local config"
        tag_digest=$("$crane" digest "$tag") || fail "could not recheck the version tag"
        [[ $tag_digest == "$digest" ]] || fail "version tag changed during image verification"
        printf 'digest=%s\n' "$digest" >> "$GITHUB_OUTPUT"
        printf 'Verified image %s\n' "$image@$digest"
        ;;
    promote)
        [[ $# -eq 2 ]] || usage
        image=$1
        digest=$2
        validate_image "$image"
        validate_digest "$digest"

        "$crane" manifest "$image@$digest" >/dev/null || fail "verified image digest is not available: $image@$digest"
        "$crane" tag "$image@$digest" latest
        latest_digest=$("$crane" digest "$image:latest") || fail "could not verify the latest image tag"
        [[ $latest_digest == "$digest" ]] ||
            fail "latest points to $latest_digest instead of requested digest $digest"
        printf 'Promoted %s to latest\n' "$image@$digest"
        ;;
    *)
        usage
        ;;
esac
