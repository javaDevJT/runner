#!/usr/bin/env python3
"""Exercise runner image publication with an offline fake Crane executable."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "publish-runner-image.sh"
IMAGE = "ghcr.io/javadevjt/runner"
VERSION = "1.2.3"

FAKE_CRANE = r'''#!/usr/bin/env python3
import hashlib
import json
import os
from pathlib import Path
import sys
import tarfile

state_path = Path(os.environ["CRANE_FAKE_STATE"])
command, *args = sys.argv[1:]

def load_state():
    return json.loads(state_path.read_text())

def save_state(state):
    state_path.write_text(json.dumps(state))

if command == "push":
    archive, tag = args
    with tarfile.open(archive, "r") as tar:
        saved = json.load(tar.extractfile("manifest.json"))
        config = tar.extractfile(saved[0]["Config"]).read()
        layers = [tar.extractfile(name).read() for name in saved[0]["Layers"]]
    config_digest = "sha256:" + hashlib.sha256(config).hexdigest()
    if os.environ.get("CRANE_FAKE_BAD_CONFIG"):
        config_digest = "sha256:" + "f" * 64
    manifest = {
        "schemaVersion": 2,
        "mediaType": "application/vnd.docker.distribution.manifest.v2+json",
        "config": {"mediaType": "application/vnd.docker.container.image.v1+json",
                   "size": len(config), "digest": config_digest},
        "layers": [{"mediaType": "application/vnd.docker.image.rootfs.diff.tar",
                    "size": len(layer),
                    "digest": "sha256:" + hashlib.sha256(layer).hexdigest()}
                   for layer in layers],
    }
    digest = "sha256:" + hashlib.sha256(
        json.dumps(manifest, separators=(",", ":")).encode()
    ).hexdigest()
    save_state({"digest": digest, "manifest": manifest, "refs": {tag: digest}})
elif command == "digest":
    ref = args[0]
    state = load_state()
    if "@" in ref:
        digest = ref.rsplit("@", 1)[1]
    else:
        tag = ref.rsplit(":", 1)[1]
        digest = state["refs"].get(ref)
        if tag == "latest" and os.environ.get("CRANE_FAKE_BAD_LATEST"):
            digest = "sha256:" + "e" * 64
    if not digest:
        sys.exit(1)
    print(digest)
elif command == "manifest":
    digest = args[0].rsplit("@", 1)[1]
    state = load_state()
    if digest != state["digest"]:
        sys.exit(1)
    print(json.dumps(state["manifest"], separators=(",", ":")))
elif command == "tag":
    source, tag = args
    digest = source.rsplit("@", 1)[1]
    state = load_state()
    if digest != state["digest"]:
        sys.exit(1)
    repository = source.rsplit("@", 1)[0]
    state["refs"][repository + ":" + tag] = digest
    save_state(state)
else:
    raise SystemExit("unexpected crane command: " + command)
'''


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def create_archive(path):
    layer = b"offline test layer"
    layer_path = "b" * 64 + "/layer.tar"
    config_path = "a" * 64 + ".json"
    config = json.dumps(
        {
            "architecture": "amd64",
            "os": "linux",
            "rootfs": {"type": "layers", "diff_ids": ["sha256:" + sha256(layer)]},
        },
        separators=(",", ":"),
    ).encode()
    manifest = json.dumps(
        [{"Config": config_path, "RepoTags": ["runner:test"], "Layers": [layer_path]}],
        separators=(",", ":"),
    ).encode()
    with tarfile.open(path, "w") as tar:
        for name, data in (
            ("manifest.json", manifest),
            (config_path, config),
            (layer_path, layer),
        ):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, __import__("io").BytesIO(data))


class PublishRunnerImageTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)
        self.archive = self.work / "runner.tar"
        self.output = self.work / "github-output"
        self.output.touch()
        self.state = self.work / "crane-state.json"
        self.crane = self.work / "crane"
        self.crane.write_text(FAKE_CRANE)
        self.crane.chmod(0o755)
        create_archive(self.archive)

    def run_script(self, *args, **extra_env):
        env = os.environ.copy()
        env.update(
            {
                "CRANE": str(self.crane),
                "CRANE_FAKE_STATE": str(self.state),
                "GITHUB_OUTPUT": str(self.output),
                "IMAGE_SHA256": sha256(self.archive.read_bytes()),
            }
        )
        env.update(extra_env)
        return subprocess.run(
            [str(SCRIPT), *args], cwd=ROOT, env=env, text=True, capture_output=True
        )

    def test_publish_then_promote_exact_digest(self):
        published = self.run_script("publish", str(self.archive), IMAGE, VERSION)
        self.assertEqual(published.returncode, 0, published.stderr)
        state = json.loads(self.state.read_text())
        digest = state["digest"]
        self.assertEqual(self.output.read_text(), f"digest={digest}\n")

        promoted = self.run_script("promote", IMAGE, digest)
        self.assertEqual(promoted.returncode, 0, promoted.stderr)
        state = json.loads(self.state.read_text())
        self.assertEqual(state["refs"][f"{IMAGE}:latest"], digest)

    def test_publish_rejects_registry_config_mismatch(self):
        result = self.run_script(
            "publish", str(self.archive), IMAGE, VERSION, CRANE_FAKE_BAD_CONFIG="1"
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("does not match local config", result.stderr)
        self.assertEqual(self.output.read_text(), "")

    def test_promote_rejects_latest_that_does_not_match_digest(self):
        published = self.run_script("publish", str(self.archive), IMAGE, VERSION)
        self.assertEqual(published.returncode, 0, published.stderr)
        digest = json.loads(self.state.read_text())["digest"]
        promoted = self.run_script(
            "promote", IMAGE, digest, CRANE_FAKE_BAD_LATEST="1"
        )
        self.assertNotEqual(promoted.returncode, 0)
        self.assertIn("instead of requested digest", promoted.stderr)


if __name__ == "__main__":
    unittest.main()
