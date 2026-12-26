#!/bin/bash
# This runs before dockerd, in the network-isolated guest only.
set -euo pipefail
[[ $PPID == 1 && $EUID == 0 && -f /ci/check-runner-buildkit.py ]]
grep -qw 'runner.fixture=1' /proc/cmdline
umask 077
secrets=/run/builder
mkdir -m 0700 "$secrets" /ci/buildkit-client
mkdir -p /var/lib/buildkit
cd "$secrets"
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -subj /CN=fixture-ca \
    -addext basicConstraints=critical,CA:TRUE -days 1 -keyout ca.key -out ca.pem 2>/dev/null
for id in client server registry; do
    usage=serverAuth
    if [[ $id == client ]]; then usage=clientAuth; fi
    openssl req -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -subj "/CN=$id" \
        -keyout "$id.key" -out "$id.csr" 2>/dev/null
    printf 'basicConstraints=critical,CA:FALSE\nextendedKeyUsage=%s\n' "$usage" > "$id.ext"
    if [[ $id = server ]]; then echo 'subjectAltName=DNS:buildkit' >> "$id.ext"; fi
    if [[ $id = registry ]]; then echo 'subjectAltName=IP:127.0.0.1,DNS:localhost' >> "$id.ext"; fi
    openssl x509 -req -in "$id.csr" -days 1 -CA ca.pem -CAkey ca.key -CAcreateserial \
        -extfile "$id.ext" -out "$id.pem" 2>/dev/null
done
install -m400 -o 1001 -g 1001 ca.pem client.pem client.key /ci/buildkit-client/
chmod 0555 /ci/buildkit-client
# Only the disposable client files will be mounted into the job's namespace.
echo '127.0.0.1 buildkit localhost' >> /etc/hosts
chmod 0644 /etc/hosts
# Give this boot an independent registry. Its credentials and data never
# enter the initrd, the Docker Engine fixture, or a release layer.
python3 -B - <<'PY'
import bcrypt
from pathlib import Path
import secrets

password = secrets.token_hex(24).encode()
Path("registry-password").write_bytes(password)
Path("htpasswd").write_bytes(b"fixture:" + bcrypt.hashpw(password, bcrypt.gensalt()) + b"\n")
PY
cat > registry.yml <<'YAML'
version: 0.1
log:
  level: warn
storage:
  filesystem:
    rootdirectory: /run/builder/registry
http:
  addr: 127.0.0.1:5001
  tls:
    certificate: /run/builder/registry.pem
    key: /run/builder/registry.key
auth:
  htpasswd:
    realm: fixture
    path: /run/builder/htpasswd
YAML
cat > buildkitd.toml <<'TOML'
[registry."127.0.0.1:5001"]
  # BuildKit otherwise selects plaintext for loopback even with an explicit CA.
  http = false
  ca = ["/run/builder/ca.pem"]
TOML
docker-registry serve "$secrets/registry.yml" > "$secrets/registry.log" 2>&1 &
registry=$!
buildkitd --config "$secrets/buildkitd.toml" --addr tcp://127.0.0.1:1234 \
    --tlscacert "$secrets/ca.pem" --tlscert "$secrets/server.pem" \
    --tlskey "$secrets/server.key" --oci-worker=true --oci-worker-binary=/usr/bin/runc \
    --oci-worker-snapshotter=native --oci-worker-net=host --containerd-worker=false \
    --root /var/lib/buildkit > /run/buildkit.log 2>&1 &
daemon=$!
cleanup() {
    kill "$daemon" "$registry" 2>/dev/null || :
    wait "$daemon" 2>/dev/null || :
    wait "$registry" 2>/dev/null || :
    rm -rf -- "$secrets" /ci/buildkit-client
}
trap cleanup EXIT
for ((n=0;n<90;n++)); do
    kill -0 "$daemon" || { echo "BuildKit stopped before accepting jobs" >&2; exit 1; }
    kill -0 "$registry" || { echo "Fixture registry stopped before accepting jobs" >&2; exit 1; }
    if grep -Fq 'running server' /run/buildkit.log &&
        [[ $(curl -s -o /dev/null --cacert ca.pem --max-time 5 -w '%{http_code}' https://127.0.0.1:5001/v2/) == 401 ]]; then
        break
    fi
    sleep 1
done
grep -Fq 'running server' /run/buildkit.log || { echo "BuildKit startup timed out" >&2; exit 1; }
[[ $(curl -s -o /dev/null --cacert ca.pem --max-time 5 -w '%{http_code}' https://127.0.0.1:5001/v2/) == 401 ]] ||
    { echo "Fixture registry did not require authentication" >&2; exit 1; }
cd /
umask 022
unshare --mount --propagation private python3 -B /ci/check-runner-buildkit.py
