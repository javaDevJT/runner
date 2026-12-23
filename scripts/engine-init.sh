#!/bin/bash
# PID 1 in a short-lived Linux guest. No external interfaces or host mounts.
set -euo pipefail
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin HOME=/root
# runc uses pivot_root when it starts a container. Linux cannot pivot
# away from the initial ramfs, so move PID 1 onto a normal mount first.
if [[ ${1-} != run ]]; then
    mkdir -p /guest
    mount -t tmpfs -o size=3G tmpfs /guest
    cp -a /bin /ci /etc /init /lib /lib64 /root /sbin /usr /var /guest/
    mkdir -p /guest/{dev,home,proc,run,sys,tmp}
    exec busybox switch_root /guest /init run
fi
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
exec </dev/console >/dev/console 2>&1
# This guest has no udev to install the Linux aliases used by Bash process
# substitution and tools that accept /dev/stdin as a filename.
busybox ln -s /proc/self/fd /dev/fd
busybox ln -s /proc/self/fd/0 /dev/stdin
busybox ln -s /proc/self/fd/1 /dev/stdout
busybox ln -s /proc/self/fd/2 /dev/stderr
finish() {
    if [[ $1 != 0 ]]; then
        echo "Container fixture failed with status $1"
        for file in /run/dockerd.log /run/registry.log; do
            if [[ -f "$file" ]]; then tail -n 12 "$file"; fi
        done
    fi
    busybox poweroff -f
}
trap 'finish "$?"' EXIT
mkdir -p /dev/pts /dev/shm /sys/fs/cgroup /run /var/lib/docker /tmp
mount -t devpts devpts /dev/pts
mount -t tmpfs tmpfs /dev/shm
mount -t cgroup2 none /sys/fs/cgroup
mount -t tmpfs tmpfs /var/lib/docker
mount --make-rshared /
ip link set lo up
echo 'Linux guest up'
export NODE=/ci/runner/externals/node24/bin/node
unshare --mount --propagation private python3 -B /ci/check_runner_mounted.py
bash /ci/buildkit-test.sh
echo 'RUNNER_BUILDKIT_PASSED'
if [[ ! -f /lib/modules/$(uname -r)/modules.dep.bin ]]; then depmod -a; fi
for driver in bridge br_netfilter veth nf_nat iptable_nat ip_tables nf_tables; do
    modprobe "$driver"
done
echo 'Starting isolated Docker daemon and registry'
cat > /run/registry.yml <<'REGISTRY'
version: 0.1
log:
  level: warn
storage:
  filesystem:
    rootdirectory: /tmp/registry-data
http:
  addr: 127.0.0.1:5000
REGISTRY
docker-registry serve /run/registry.yml >/run/registry.log 2>&1 &
dockerd --storage-driver=vfs --exec-opt native.cgroupdriver=cgroupfs >/run/dockerd.log 2>&1 &
daemon=$!
for ((attempt=0; attempt<120; attempt++)); do
    kill -0 "$daemon"
    if curl -fs --unix-socket /var/run/docker.sock http://localhost/_ping >/dev/null && \
        curl -fs http://127.0.0.1:5000/v2/ >/dev/null; then break; fi
    sleep 1
done
export DOCKER_HOST=unix:///var/run/docker.sock
curl -fs --unix-socket /var/run/docker.sock http://localhost/_ping >/dev/null
curl -fs http://127.0.0.1:5000/v2/ >/dev/null
image=127.0.0.1:5000/runner/job:ci
docker import /ci/fixture.tar "$image"
docker push "$image" >/dev/null
echo "Running the container, service, port and cleanup checks"
python3 /ci/check-runner-containers.py --image "$image" --rattle /ci/runner/bin/Runner.Listener --timeout 480 \
    --runtime-rootfs /ci/fixture.tar
echo 'RUNNER_DOCKER_FIXTURE_PASSED'
