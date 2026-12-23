#!/usr/bin/env bash
# Run from the guest filesystem root. BuildKit mounts the inputs read-only
# below run/, which is excluded from the initramfs.
set -euo pipefail
umask 022

test -d ci/archives
test -f run/worker/.runner-package
test -x run/worker/bin/Runner.Listener
mkdir -p ci/runner usr/bin usr/local/lib/docker/cli-plugins
tar -C run/fixture -cf "$PWD/ci/fixture.tar" .
install -m 755 run/tools/bin/* run/tools/buildkitd usr/bin/
install -m 755 run/tools/docker-buildx usr/local/lib/docker/cli-plugins/docker-buildx

# Keep worker registration, unrelated tools and the rest of its home out.
cp -R run/worker/bin ci/runner/bin
install -m 644 run/worker/.runner-package ci/runner/
install -m 755 run/worker/{run,config,svc}.sh ci/runner/
for runtime in node24 node24_alpine; do
    node="externals/$runtime/bin/node"
    install -D -m 755 "run/worker/$node" "ci/runner/$node"
done

mkdir boot-test
cp boot/vmlinuz-* boot-test/kernel
find . -xdev \
    \( -path ./boot -o -path ./boot-test -o -path ./dev -o -path ./sys -o -path ./proc -o -path ./run \) \
    -prune -o -print0 | cpio --null -o -H newc -C 65536 --owner=0:0 > boot-test/initrd
