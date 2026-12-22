FROM ubuntu:24.04 AS build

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

FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive
ENV ImageOS=ubuntu24

# 'gpg-agent' and 'software-properties-common' are needed for the 'add-apt-repository' command that follows.
#
# 'libatomic1' supplies libatomic.so.1 to Node.js 25 and later when workflows install them.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl gpg-agent jq libatomic1 lsb-release openssl software-properties-common sudo unzip \
    && rm -rf /var/lib/apt/lists/*

# Configure git-core/ppa based on guidance here:  https://git-scm.com/download/linux
RUN add-apt-repository ppa:git-core/ppa \
    && apt update -y \
    && apt install -y git \
    && rm -rf /var/lib/apt/lists/*

RUN adduser --disabled-password --gecos "" --uid 1001 runner \
    && groupadd docker --gid 123 \
    && usermod -aG sudo runner \
    && usermod -aG docker runner \
    && echo "%sudo   ALL=(ALL:ALL) NOPASSWD:ALL" > /etc/sudoers \
    && echo "Defaults env_keep += \"DEBIAN_FRONTEND\"" >> /etc/sudoers \
    && chmod 777 /home/runner

WORKDIR /home/runner

COPY --chown=runner:docker --from=build /actions-runner .
COPY --from=build /docker-bin/ /usr/bin/
COPY --from=build /usr/local/lib/docker/cli-plugins/docker-buildx /usr/local/lib/docker/cli-plugins/docker-buildx

USER runner
