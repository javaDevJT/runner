import hashlib
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import unittest


class ComposeConsumerTests(unittest.TestCase):
    def setUp(self):
        fixture = runpy.run_path(str(Path(__file__).with_name("check-runner-compose.py")))
        inputs = fixture["steps"]()[1]["inputs"]["map"]
        self.script = next(row["value"] for row in inputs if row["key"] == "script")
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.bin = Path(directory.name)
        (self.bin / "sha256sum").symlink_to(shutil.which("sha256sum"))
        self.config = self.bin / "docker config"
        self.plugin = self.config / "cli-plugins/docker-compose"
        self.standalone = self.bin / "compose"
        version = f"Docker Compose version {fixture['COMPOSE_VERSION']}"
        self.binary = f"#!/bin/sh\n[ \"$*\" = version ] || exit 1\necho '{version}'\n".encode()
        self.env = {
            "PATH": str(self.bin),
            "DOCKER_CONFIG": str(self.config),
            "EXPECTED_VERSION": fixture["COMPOSE_VERSION"],
            "EXPECTED_SHA256": hashlib.sha256(self.binary).hexdigest(),
        }

    @staticmethod
    def install(path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        path.chmod(0o755)

    def verify(self):
        return subprocess.run(["/bin/bash", "--noprofile", "--norc", "-c", self.script],
                              env=self.env, capture_output=True).returncode

    def test_standalone_requires_pinned_binary_and_version(self):
        self.install(self.standalone, self.binary)
        self.assertEqual(self.verify(), 0)
        self.env["EXPECTED_VERSION"] = "v0"
        self.assertNotEqual(self.verify(), 0)

    def test_docker_requires_its_own_plugin_even_with_compose_on_path(self):
        self.install(self.standalone, self.binary)
        self.install(self.bin / "docker", b'#!/bin/sh\n[ "$*" = "compose version" ] || exit 1\n'
                    b'exec "$DOCKER_CONFIG/cli-plugins/docker-compose" version\n')
        self.assertNotEqual(self.verify(), 0)
        self.install(self.plugin, self.binary + b"# unpinned\n")
        self.assertNotEqual(self.verify(), 0)
        self.install(self.plugin, self.binary)
        self.assertEqual(self.verify(), 0)
        self.install(self.bin / "docker", b'#!/bin/sh\necho "Docker Compose version $EXPECTED_VERSION"\nexit 2\n')
        self.assertNotEqual(self.verify(), 0)
