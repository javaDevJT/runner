# The private worker overlay can also be exercised against the standalone
# image without granting the public build access to a private registry.
ARG WORKER_BASE=runtime

# Rebuild the affected Docker components with patched Go dependencies.
FROM golang:1.27.5-bookworm@sha256:d545147393d9f53226bb60624f0f53a6173493c9d3eb456ec800e15b9152036e AS docker-tools
RUN apt-get update && apt-get install -y --no-install-recommends jq \
    && rm -rf /var/lib/apt/lists/*
COPY build-runner-tools.sh /tmp/
ARG DOCKER_VERSION=29.10.2
ARG BUILDX_VERSION=0.39.1
RUN bash /tmp/build-runner-tools.sh "$DOCKER_VERSION" "$BUILDX_VERSION" /tools

FROM ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09 AS build

ARG TARGETOS
ARG TARGETARCH
ARG RUNNER_CONTAINER_HOOKS_VERSION=0.9.1

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates coreutils curl grep mawk sed unzip \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /actions-runner
COPY runner.tar.gz .
RUN set -eu; \
    test "${TARGETOS}/${TARGETARCH}" = linux/amd64; \
    tar -xzf runner.tar.gz; \
    test "$(cat .runner-package)" = rattle-linux-x64; \
    test -x bin/Runner.Listener; \
    test -x bin/Runner.Worker; \
    test ! -L bin/Runner.Worker; \
    listener_sha="$(sha256sum < bin/Runner.Listener)"; \
    test "$listener_sha" = "$(sha256sum < bin/Runner.Worker)"; \
    test -x run.sh; \
    test -x config.sh; \
    test -x svc.sh; \
    test -x externals/node24/bin/node; \
    test -x externals/node24_alpine/bin/node; \
    mv externals/node24_alpine/bin/node /node-alpine; \
    rm runner.tar.gz

RUN set -eu; \
    hooks_url="https://github.com/actions/runner-container-hooks/releases/download/v${RUNNER_CONTAINER_HOOKS_VERSION}"; \
    hooks_k8s="actions-runner-hooks-k8s-${RUNNER_CONTAINER_HOOKS_VERSION}.zip"; \
    curl -fL -o "$hooks_k8s" "${hooks_url}/${hooks_k8s}"; \
    curl -fL -o "${hooks_k8s}.sha256" "${hooks_url}/${hooks_k8s}.sha256"; \
    sha256sum -c "${hooks_k8s}.sha256"; \
    unzip -q "$hooks_k8s" -d ./k8s; \
    rm "$hooks_k8s" "${hooks_k8s}.sha256"; \
    hooks_k8s_novolume="actions-runner-hooks-k8s-novolume-${RUNNER_CONTAINER_HOOKS_VERSION}.zip"; \
    curl -fL -o "$hooks_k8s_novolume" "${hooks_url}/${hooks_k8s_novolume}"; \
    curl -fL -o "${hooks_k8s_novolume}.sha256" "${hooks_url}/${hooks_k8s_novolume}.sha256"; \
    sha256sum -c "${hooks_k8s_novolume}.sha256"; \
    unzip -q "$hooks_k8s_novolume" -d ./k8s-novolume; \
    rm "$hooks_k8s_novolume" "${hooks_k8s_novolume}.sha256"; \
    test -s k8s/index.js; \
    test -s k8s-novolume/index.js

# The Alpine runtime needs the musl loader present in Alpine job containers.
FROM alpine:3.21@sha256:bc21487101ae47172509130ee1092cc273a831968d64b617776d1f69c81e42ab AS alpine-runtime
COPY --from=build /node-alpine /node
RUN /node --version | grep -q '^v24\.'

FROM ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09 AS runtime

ENV DEBIAN_FRONTEND=noninteractive
ENV ImageOS=ubuntu24

# Keep Git, OpenSSH and the libraries used by the Node runtime available.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl git jq libatomic1 login lsb-release openssh-client openssl passwd sudo unzip \
    && rm -rf /var/lib/apt/lists/*

RUN adduser --disabled-password --gecos "" --uid 1001 runner \
    && groupadd docker --gid 123 \
    && usermod -aG sudo runner \
    && usermod -aG docker runner \
    && echo "%sudo   ALL=(ALL:ALL) NOPASSWD:ALL" > /etc/sudoers \
    && echo "Defaults env_keep += \"DEBIAN_FRONTEND\"" >> /etc/sudoers \
    && chmod 0440 /etc/sudoers \
    && visudo -c -f /etc/sudoers \
    && chmod 755 /home/runner

WORKDIR /home/runner

COPY --chown=runner:docker --from=build /actions-runner .
COPY --chown=runner:docker --from=alpine-runtime /node ./externals/node24_alpine/bin/node
COPY --from=docker-tools /tools/bin/ /usr/bin/
COPY --from=docker-tools /tools/docker-buildx /usr/local/lib/docker/cli-plugins/docker-buildx
COPY --chown=runner:docker image-smoke.sh /tmp/runner-image-smoke.sh

USER runner
RUN /bin/bash /tmp/runner-image-smoke.sh \
    && rm /tmp/runner-image-smoke.sh

# Keep the operator's tools, Node installations, plugins and hook assets.
# Replace the complete old bin tree, including its managed runtime and DLLs.
FROM ${WORKER_BASE} AS managed-worker
USER root
WORKDIR /home/runner
# The private builder can materialize a full filesystem per layer. Keep the
# base validation, removal and installation together in one offline snapshot.
RUN --network=none --mount=type=bind,from=build,source=/actions-runner,target=/runner-package \
    set -eu; \
    test "$(pwd -P)" = /home/runner; \
    test "$(id -u runner):$(id -g runner)" = 1001:1001; \
    for file in .runner .runner_migrated .credentials .credentials_migrated .credentials_rsaparams \
        .service .runner-rattle .runner-current .runner-releases; do \
        test ! -e "$file" && test ! -L "$file" || exit 1; \
    done; \
    test -x bin/Runner.Listener; \
    rm -rf bin; \
    rm -f run.sh config.sh svc.sh .runner-package; \
    cp -R /runner-package/bin ./bin; \
    cp /runner-package/run.sh /runner-package/config.sh /runner-package/svc.sh /runner-package/.runner-package ./
USER 1001:1001
RUN --network=none set -eu; \
    test "$(id -u):$(id -g)" = 1001:1001; \
    test "$(cat .runner-package)" = rattle-linux-x64; \
    test -x bin/Runner.Listener; test -x bin/Runner.Worker; \
    test ! -L bin/Runner.Listener; test ! -L bin/Runner.Worker; \
    test ! -e bin/Runner.Listener.dll; test ! -e bin/Runner.Worker.dll; \
    test "$(sha256sum < bin/Runner.Listener)" = "$(sha256sum < bin/Runner.Worker)"; \
    test -r bin/hashFiles/index.js; test -x /bin/sh; \
    test -x externals/node24_alpine/bin/node; \
    test "$(externals/node24/bin/node -p 'process.versions.node.split(".")[0]')" = 24; \
    ./bin/Runner.Listener --version; \
    git --version; docker --version; docker buildx version
ENTRYPOINT ["/home/runner/bin/Runner.Listener"]
CMD ["run"]

# Exercise a real Docker Engine on workers which expose only BuildKit.
# No host socket, nested privileges, KVM or external network are required.
FROM busybox:1.37.0-musl@sha256:ab3c17bffe320906cb217e1ef8d840a2c188a4a133b53216f6f10acb6360981d AS fixture

FROM ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09 AS guest
SHELL ["/bin/bash", "-euo", "pipefail", "-c"]
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        busybox-static ca-certificates cpio curl docker-registry iproute2 iptables kmod libatomic1 \
        linux-image-virtual openssl procps python3 python3-bcrypt \
    && rm -rf /var/lib/apt/lists/*
COPY --from=fixture / /fixture/
RUN mkdir -p /ci && tar -C /fixture -cf /ci/fixture.tar .
COPY check-runner-containers.py check-runner-buildkit.py buildkit-test.sh runner_fixture.py runner_oci.py /ci/
COPY check-runner-commons.py /ci/check_runner_commons.py
COPY check-runner-mounted.py /ci/check_runner_mounted.py
RUN python3 -B /ci/check-runner-buildkit.py --stage
COPY --from=docker-tools /tools/bin/ /usr/bin/
COPY --from=docker-tools /tools/buildkitd /usr/bin/buildkitd
COPY --from=docker-tools /tools/docker-buildx /usr/local/lib/docker/cli-plugins/docker-buildx
# Exercise the installed overlay and its retained Node executables. No base
# home directory, worker registration or private tools enter the guest.
COPY --from=managed-worker /home/runner/bin/ /ci/runner/bin/
COPY --from=managed-worker /home/runner/.runner-package /home/runner/run.sh /home/runner/config.sh /home/runner/svc.sh /ci/runner/
COPY --from=managed-worker /home/runner/externals/node24/bin/node /ci/runner/externals/node24/bin/node
COPY --from=managed-worker /home/runner/externals/node24_alpine/bin/node /ci/runner/externals/node24_alpine/bin/node
COPY --chmod=755 engine-init.sh /init
RUN mkdir /boot-test \
    && cp /boot/vmlinuz-* /boot-test/kernel \
    && cd / && find . -xdev \
         \( -path ./boot -o -path ./boot-test -o -path ./fixture -o -path ./dev -o -path ./sys -o -path ./proc -o -path ./run \) \
         -prune -o -print0 | cpio --null -o -H newc -C 65536 --owner=0:0 > /boot-test/initrd

FROM ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09 AS docker-test
RUN apt-get update && apt-get install -y --no-install-recommends qemu-system-x86 \
    && rm -rf /var/lib/apt/lists/*
SHELL ["/bin/bash", "-euo", "pipefail", "-c"]
RUN --network=none --mount=type=bind,from=guest,source=/boot-test,target=/test \
    timeout 30m qemu-system-x86_64 -machine q35,accel=tcg -cpu max -m 4096 -smp 2 \
        -nodefaults -no-reboot -display none -serial stdio -nic none \
        -kernel /test/kernel -initrd /test/initrd \
        -append 'console=ttyS0 quiet loglevel=3 rootfstype=ramfs rdinit=/init panic=1 random.trust_cpu=on runner.fixture=1' \
        | tee /tmp/guest.log \
    && tr -d '\r' </tmp/guest.log | grep -Fx 'RUNNER_BUILDKIT_PASSED' \
    && tr -d '\r' </tmp/guest.log | grep -Fx 'RUNNER_DOCKER_FIXTURE_PASSED' \
    && touch /tmp/offline-passed

# Keep the guest and its output out of both archives. The read-only mount
# makes the successful guest run a prerequisite in this same BuildKit solve.
FROM managed-worker AS verified-worker
RUN --network=none --mount=type=bind,from=docker-test,source=/tmp/offline-passed,target=/tmp/offline-passed \
    test -f /tmp/offline-passed

FROM runtime AS verified-release
RUN --network=none --mount=type=bind,from=docker-test,source=/tmp/offline-passed,target=/tmp/offline-passed \
    test -f /tmp/offline-passed

# Local Docker mode runs the image smoke checks on the standalone tag.
FROM runtime AS release
