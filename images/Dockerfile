FROM ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09 AS build

ARG TARGETOS
ARG TARGETARCH
ARG RUNNER_CONTAINER_HOOKS_VERSION=0.9.1
ARG DOCKER_VERSION=29.10.2
ARG BUILDX_VERSION=0.39.1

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

RUN set -eu; \
    docker_url="https://download.docker.com/linux/static/stable/x86_64/docker-${DOCKER_VERSION}.tgz"; \
    docker_archive="docker-${DOCKER_VERSION}.tgz"; \
    curl -fL -o "$docker_archive" "${docker_url}"; \
    curl -fL -o "${docker_archive}.sha256" "${docker_url}.sha256"; \
    sha256sum -c "${docker_archive}.sha256"; \
    tar -xzf "$docker_archive"; \
    rm "$docker_archive" "${docker_archive}.sha256"; \
    install -d /docker-bin; \
    install -m 755 docker/* /docker-bin/; \
    rm -rf docker; \
    mkdir -p /usr/local/lib/docker/cli-plugins; \
    buildx_url="https://github.com/docker/buildx/releases/download/v${BUILDX_VERSION}"; \
    curl -fL -o docker-buildx "${buildx_url}/buildx-v${BUILDX_VERSION}.linux-amd64"; \
    curl -fL -o buildx-checksums.txt "${buildx_url}/checksums.txt"; \
    awk -v expected="*buildx-v${BUILDX_VERSION}.linux-amd64" '$2 == expected { print; matches++ } END { if (matches != 1) exit 1 }' buildx-checksums.txt > buildx-checksum; \
    test "$(wc -l < buildx-checksum)" -eq 1; \
    sed -E 's/^([0-9a-f]{64}) \*.*$/\1  docker-buildx/' buildx-checksum | sha256sum -c -; \
    install -m 755 docker-buildx /usr/local/lib/docker/cli-plugins/docker-buildx; \
    rm docker-buildx buildx-checksums.txt buildx-checksum

# The Alpine runtime needs the musl loader present in Alpine job containers.
FROM alpine:3.21@sha256:bc21487101ae47172509130ee1092cc273a831968d64b617776d1f69c81e42ab AS alpine-runtime
COPY --from=build /node-alpine /node
RUN /node --version | grep -q '^v24\.'

# Exercise a real Docker Engine on workers which expose only BuildKit.
# No host socket, nested privileges, KVM or external network are required.
FROM busybox:1.37.0-musl@sha256:ab3c17bffe320906cb217e1ef8d840a2c188a4a133b53216f6f10acb6360981d AS fixture

FROM ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09 AS guest
SHELL ["/bin/bash", "-euo", "pipefail", "-c"]
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        busybox-static cpio curl docker-registry iproute2 iptables kmod libatomic1 \
        linux-image-virtual openssl procps python3 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=fixture / /fixture/
RUN mkdir -p /ci && tar -C /fixture -cf /ci/fixture.tar .
COPY --from=build /docker-bin/ /usr/bin/
COPY --from=build /actions-runner/ /ci/runner/
COPY --from=alpine-runtime /node /ci/runner/externals/node24_alpine/bin/node
COPY check-runner-containers.py runner_fixture.py /ci/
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
    timeout 18m qemu-system-x86_64 -machine q35,accel=tcg -cpu max -m 4096 -smp 2 \
        -nodefaults -no-reboot -display none -serial stdio -nic none \
        -kernel /test/kernel -initrd /test/initrd \
        -append 'console=ttyS0 quiet loglevel=3 rdinit=/init panic=1 random.trust_cpu=on' \
        | tee /tmp/guest.log \
    && tr -d '\r' </tmp/guest.log | grep -Fx 'RUNNER_DOCKER_FIXTURE_PASSED'

FROM ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09 AS runtime

ENV DEBIAN_FRONTEND=noninteractive
ENV ImageOS=ubuntu24

# Keep Git, OpenSSH and the libraries used by the Node runtime available.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl git jq libatomic1 lsb-release openssh-client openssl sudo unzip \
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
COPY --from=build /docker-bin/ /usr/bin/
COPY --from=build /usr/local/lib/docker/cli-plugins/docker-buildx /usr/local/lib/docker/cli-plugins/docker-buildx
COPY --chown=runner:docker image-smoke.sh /tmp/runner-image-smoke.sh

USER runner
RUN /bin/bash /tmp/runner-image-smoke.sh \
    && rm /tmp/runner-image-smoke.sh
