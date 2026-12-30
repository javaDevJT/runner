#!/usr/bin/env bash
set -euo pipefail

usage() {
    echo "Usage: $0 RATTLE_LINUX_X64_TARBALL [LOCAL_IMAGE_TAG]" >&2
    echo "       $0 RATTLE_LINUX_X64_TARBALL IMAGE_TAG DESTINATION_TAR" >&2
    echo "       $0 --worker-base IMAGE@sha256:DIGEST [--pilot COMMIT ARCHIVE_SHA256] RATTLE_LINUX_X64_TARBALL IMAGE_TAG DESTINATION_TAR" >&2
    exit 2
}

worker_base=
pilot_commit=
pilot_digest=
if [[ ${1-} == --worker-base ]]; then
    [[ $# -ge 5 && $2 =~ ^[a-z0-9][a-z0-9._:/-]*@sha256:[0-9a-f]{64}$ ]] || usage
    worker_base=$2
    shift 2
    if [[ $1 == --pilot ]]; then
        [[ $# == 6 && $2 =~ ^[0-9a-f]{40}$ && $3 =~ ^[0-9a-f]{64}$ ]] || usage
        pilot_commit=$2
        pilot_digest=$3
        shift 3
    fi
    [[ $# == 3 ]] || usage
fi
[[ ${1-} != --pilot ]] || usage
[[ $# -ge 1 && $# -le 3 && ( $# -ne 3 || -n $2 && -n $3 ) ]] || usage
archive=$(realpath -- "$1")
image_tag=${2:-runner-rattle:local-check}
buildkit_export=false
destination_tar=
if [[ $# -eq 3 ]]; then
    buildkit_export=true
    destination_tar=$(realpath -m -- "$3")
fi
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
[[ -f $archive && -r $archive ]] || { echo "runner archive is not a readable file: $archive" >&2; exit 2; }
command -v docker >/dev/null || { echo "docker CLI is required to build or export the image" >&2; exit 2; }

# One smoke script runs during the image build, as its final runtime user. This
# lets BuildKit verify the image before exporting it without loading it into a
# Docker daemon. Local mode also runs the same script in the resulting image.
context=$(mktemp -d "${TMPDIR:-/tmp}/runner-image-check.XXXXXXXX")
trap 'rm -rf -- "$context"' EXIT
install -m 644 -- "$script_dir/../images/Dockerfile" "$context/Dockerfile"
install -m 644 -- "$archive" "$context/runner.tar.gz"
if [[ -n $pilot_commit ]]; then
    # Check the bytes entering BuildKit against the successful Contracts job.
    # Recreate the known two-file manifest so it cannot name arbitrary paths.
    if [[ $(git -C "$script_dir" rev-parse --verify HEAD) != "$pilot_commit" ]] ||
            ! git -C "$script_dir/.." diff --quiet --no-ext-diff HEAD -- scripts images src; then
        echo 'Pilot checkout differs from the approved runner revision' >&2
        exit 1
    fi
    version=$(< "$script_dir/../src/runnerversion")
    [[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ && ${archive##*/} == "actions-runner-linux-x64-$version.tar.gz" ]] || usage
    (cd "$context" && printf '%s  runner.tar.gz\n' "$pilot_digest" | sha256sum --check --status -)
    (cd "${archive%/*}" && sha256sum "${archive##*/}" runner.verdict.axioms | cmp - SHA256SUMS)
    cmp "$script_dir/../src/Runner.Rattle/foreign-contracts.txt" "${archive%/*}/runner.verdict.axioms"
fi
cat > "$context/image-smoke.sh" <<'SMOKE'
#!/usr/bin/env bash
set -euo pipefail

test "$(id -u)" = 1001
test "$(id -un)" = runner
case " $(id -G) " in *" 123 "*) ;; *) echo "runner is missing docker group 123" >&2; exit 1 ;; esac
test -w /home/runner
for path in \
    bin/Runner.Listener bin/Runner.Worker run.sh config.sh svc.sh \
    externals/node24/bin/node externals/node24_alpine/bin/node \
    k8s/index.js k8s-novolume/index.js; do
    test -s "$path"
done
for path in runner.tar.gz docker docker-buildx buildx-checksums.txt buildx-checksum \
    docker-*.tgz docker-*.tgz.sha256 actions-runner-hooks-*.zip*; do
    test ! -e "$path"
done
test -x bin/Runner.Listener
test -x bin/Runner.Worker
test ! -L bin/Runner.Worker
listener_sha=$(sha256sum < bin/Runner.Listener)
test "$listener_sha" = "$(sha256sum < bin/Runner.Worker)"
test -x run.sh
test -x config.sh
test -x svc.sh
test -x externals/node24/bin/node
test -x externals/node24_alpine/bin/node
test -x /usr/bin/docker
test -x /usr/local/lib/docker/cli-plugins/docker-buildx
./bin/Runner.Listener --version >/dev/null
smoke_workspace=$(mktemp -d)
trap 'rm -rf -- "$smoke_workspace"' EXIT
cat > "$smoke_workspace/check.sh" <<'STEP'
test "$GITHUB_ACTIONS" = true
test "$GITHUB_WORKSPACE" = "$PWD"
printf 'runner-cli-step-passed\n' > runner-cli-step.txt
STEP
./bin/Runner.Listener run --workspace "$smoke_workspace" -- check.sh
test "$(cat -- "$smoke_workspace/runner-cli-step.txt")" = runner-cli-step-passed
./externals/node24/bin/node --version >/dev/null
docker --version
docker buildx version
# Creating a remote builder without --bootstrap only writes local metadata.
export DOCKER_CONFIG="$smoke_workspace/docker" BUILDX_CONFIG="$smoke_workspace/buildx"
export DOCKER_HOST="unix://$smoke_workspace/docker.sock"
endpoint="unix://$smoke_workspace/buildkit.sock"
first=$(docker buildx create --driver remote "$endpoint")
second=$(docker buildx create --driver remote "$endpoint")
[[ -n $first && -n $second && $first != "$second" ]]
test "$(docker buildx create --name runner-explicit --driver remote "$endpoint")" = runner-explicit
containerd --version
ctr --version
for package in login passwd; do
    dpkg --compare-versions "$(dpkg-query -W -f='${Version}' "$package")" ge '1:4.13+dfsg1-4ubuntu3.4'
done
git --version
jq --version
# Private BuildKit mounts the rootfs nosuid. Validate the installed policy
# during the build and exercise elevation in a normally launched container.
test -u /usr/bin/sudo
test "$(stat -c %u /usr/bin/sudo)" = 0
case " $(id -Gn) " in *" sudo "*) ;; *) echo "runner is missing the sudo group" >&2; exit 1 ;; esac
if [[ ${1-} == --runtime ]]; then
    sudo -n true
fi
SMOKE

for helper in build-runner-tools.sh assemble-runner-guest.sh engine-init.sh buildkit-test.sh runner_fixture.py runner_oci.py \
        check-runner-containers.py check-runner-mounted.py check-runner-buildkit.py; do
    install -m 644 -- "$script_dir/$helper" "$context/$helper"
done
if [[ $buildkit_export == true ]]; then
    docker buildx version >/dev/null
else
    # Existing one- and two-argument mode still builds and checks a local tag.
    docker info >/dev/null
fi

if [[ $buildkit_export == true ]]; then
    destination_dir=$(dirname -- "$destination_tar")
    mkdir -p -- "$destination_dir"
    [[ $destination_tar != "$archive" ]] || { echo "destination tar must not replace the runner package: $destination_tar" >&2; exit 2; }
    [[ ! -e $destination_tar ]] || { echo "destination tar already exists: $destination_tar" >&2; exit 2; }
    # The guest boots the selected overlay in the same build as the export.
    # Re-run both admission checks even when the other layers are cached.
    target=(--target verified-release)
    if [[ -n $worker_base ]]; then
        target=(--target verified-worker --build-arg "WORKER_BASE=$worker_base")
        if [[ -n $pilot_commit ]]; then
            target+=(--build-arg "PILOT_RUNNER_COMMIT=$pilot_commit"
                     --label io.javadevjt.rattle.pilot-guard=v1
                     --label "org.opencontainers.image.revision=$pilot_commit")
        fi
    fi
    docker buildx build \
        --platform linux/amd64 \
        "${target[@]}" \
        --no-cache-filter managed-worker,docker-test \
        --build-arg TARGETOS=linux \
        --build-arg TARGETARCH=amd64 \
        --progress plain \
        --tag "$image_tag" \
        --file "$context/Dockerfile" \
        --output "type=docker,dest=$destination_tar" \
        "$context"

    [[ -f $destination_tar && -s $destination_tar ]] || { echo "BuildKit did not create a non-empty image tar: $destination_tar" >&2; exit 1; }
    tar -tf "$destination_tar" | awk '$0 == "manifest.json" { found = 1 } END { exit !found }' || {
        echo "BuildKit output is not a Docker image archive: $destination_tar" >&2
        exit 1
    }
    printf 'Verified BuildKit image archive: %s (%s)\n' "$destination_tar" "$image_tag"
    exit 0
fi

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

docker run --rm --interactive --platform linux/amd64 --entrypoint /bin/bash "$image_tag" -e /dev/stdin --runtime \
    < "$context/image-smoke.sh"

printf 'Verified local image: %s\n' "$image_tag"
