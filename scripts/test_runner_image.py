"""Exercise the image selection and export checks without a Docker socket."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock

from runner_fixture import require_fresh_package

SCRIPT = Path(__file__).with_name("check-runner-image.sh")
BASE = "registry.example:5000/team/worker@sha256:" + "a" * 64

FAKE_DOCKER = r'''#!/usr/bin/env python3
import io
import json
import os
import sys
import tarfile
from pathlib import Path

args = sys.argv[1:]
if args == ["buildx", "version"]:
    sys.exit(0)
assert args[:2] == ["buildx", "build"]
assert "--push" not in args and "--load" not in args
assert Path(args[-1], "runner.tar.gz").read_bytes() == b"candidate"
with open(os.environ["TRACE"], "a") as log:
    print(json.dumps(args), file=log)
target = args[args.index("--target") + 1]
if target == os.environ.get("REJECT"):
    sys.exit(1)
mode = args[args.index("--output") + 1]
if mode == "type=cacheonly":
    assert args[args.index("--no-cache-filter") + 1] == target
else:
    assert mode.startswith("type=docker,dest=")
    with tarfile.open(mode.split("dest=", 1)[1], "w") as tar:
        tar.addfile(tarfile.TarInfo("manifest.json"), io.BytesIO())
'''


class WorkerImageTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.archive = self.root / "runner.tar.gz"
        self.archive.write_bytes(b"candidate")
        self.output = self.root / "image.tar"
        self.log = self.root / "calls"
        binary = self.root / "docker"
        binary.write_text(FAKE_DOCKER)
        binary.chmod(0o755)

    def test_package_and_worker_reject_stale_runner_identity(self):
        parser = Mock()
        parser.error.side_effect = ValueError("package in use")
        dockerfile = SCRIPT.parents[1] / "images" / "Dockerfile"
        worker = dockerfile.read_text().split(" AS managed-worker", 1)[1]
        start = worker.index("for file in ")
        guard = worker[start:worker.index("done;", start) + len("done;")]

        def accepted():
            return subprocess.run(["/bin/sh", "-ec", guard], cwd=self.root).returncode == 0

        require_fresh_package(parser, self.root)
        self.assertTrue(accepted())
        for name in (".runner", ".runner_migrated", ".credentials", ".credentials_migrated",
                     ".credentials_rsaparams", ".service", ".runner-rattle", ".runner-current", ".runner-releases"):
            path = self.root / name
            for link in (False, True):
                with self.subTest(name=name, symlink=link):
                    if link:
                        path.symlink_to("missing")
                    else:
                        path.touch()
                    with self.assertRaisesRegex(ValueError, "package in use"):
                        require_fresh_package(parser, self.root)
                    self.assertFalse(accepted())
                    path.unlink()

    def build(self, *args, reject="", status=0):
        env = dict(os.environ, TRACE=str(self.log), REJECT=reject, PATH=f"{self.root}:{os.environ['PATH']}")
        result = subprocess.run(
            ["bash", SCRIPT, *args, self.archive, "runner:test", self.output],
            capture_output=True, text=True, env=env, check=False,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        self.assertEqual(self.output.exists(), status == 0)
        return [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []

    def test_default_checks_both_and_exports_standalone(self):
        calls = self.build()
        self.assertEqual([args[args.index("--target") + 1] for args in calls],
                         ["docker-test", "managed-worker", "release"])
        self.assertFalse(any(item.startswith("WORKER_BASE=") for args in calls for item in args))

    def test_pinned_base_exports_only_requested_target(self):
        calls = self.build("--worker-base", BASE)
        self.assertEqual([args[args.index("--target") + 1] for args in calls],
                         ["docker-test", "managed-worker"])
        self.assertIn(f"WORKER_BASE={BASE}", calls[-1])
        self.assertIn("--no-cache-filter", calls[-1])

    def test_unpinned_base_rejected_before_build(self):
        for invalid in ("worker:latest", BASE[:-1], BASE + ",unexpected", "https://" + BASE + " "):
            with self.subTest(invalid=invalid):
                self.assertEqual(self.build("--worker-base", invalid, status=2), [])

    def test_failed_worker_smoke_blocks_export(self):
        self.build(reject="managed-worker", status=1)
