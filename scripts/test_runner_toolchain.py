"""Exercise toolchain installation against a local, two-revision Git remote."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
import unittest


SETUP = Path(__file__).resolve().parents[1] / "src/Runner.Rattle/setup-toolchain.sh"


class ToolchainSetup(unittest.TestCase):
    def setUp(self):
        cpu = Path("/proc/cpuinfo")
        if not cpu.is_file() or "avx2" not in cpu.read_text():
            self.skipTest("bootstrap targets Linux x64 with AVX2")
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.repo = self.root / "source"
        self.target = self.root / "install"
        self.fetches = self.root / "fetches"
        self.archive = self.root / "compiler.tar.gz"
        self.env = {
            "GIT_CONFIG_NOSYSTEM": "1", "HOME": str(self.root), "PATH": os.environ["PATH"],
            "GIT_ALLOW_PROTOCOL": "file", "REAL_GIT": shutil.which("git"),
            "ARCHIVE": str(self.archive), "LOG": str(self.fetches),
        }
        self.repo.mkdir()
        self.git("init", "--quiet")
        module = self.repo / "rattle"
        module.mkdir()
        (module / "MODULE.bazel").write_text("test module\n")
        self.git("add", "rattle")
        self.git("commit", "-qm", "pin")
        self.commit = self.git("rev-parse", "HEAD")
        self.git("commit", "-qm", "advance", "--allow-empty")
        package = self.root / "prebuilt"
        package.mkdir()
        binary = package / "rattle"
        binary.write_text("#!/bin/sh\nexit 1\n")
        binary.chmod(0o755)
        (package / "BUILD-INFO.txt").touch()
        (package / "notices").mkdir()
        with tarfile.open(self.archive, "w:gz") as out:
            out.add(package, arcname=".")
        setup = SETUP.read_text()
        for key, value in {
            "UPSTREAM_URL": self.repo.as_uri(), "UPSTREAM_COMMIT": self.commit,
            "ARCHIVE_SHA256": hashlib.sha256(self.archive.read_bytes()).hexdigest(),
            "RATTLE_SHA256": hashlib.sha256(binary.read_bytes()).hexdigest(),
        }.items():
            setup, count = re.subn(f"^readonly {key}=.*$", f"readonly {key}='{value}'", setup, flags=re.M)
            self.assertEqual(count, 1)
        self.script = self.root / "setup.sh"
        self.script.write_text(setup)
        self.env["PATH"] = f"{self.root}:{self.env['PATH']}"
        self.stub("git", """
case " $* " in
    *" fetch "*)
        echo fetch >> "$LOG"
        if [ "$(wc -l < "$LOG")" -le "$FAILURES" ]; then exit 128; fi ;;
esac
exec "$REAL_GIT" "$@"
""")
        self.stub("sleep", "exit 0")
        self.stub("curl", """
while [ "$#" -gt 0 ]; do
    if [ "$1" = --output ]; then exec cp "$ARCHIVE" "$2"; fi
    shift
done
exit 1
""")

    def stub(self, name, body):
        path = self.root / name
        path.write_text("#!/bin/sh\nset -eu\n" + body + "\n")
        path.chmod(0o755)

    def git(self, *args):
        return subprocess.check_output(
            [self.env["REAL_GIT"], "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid", *args],
            cwd=self.repo, env=self.env, text=True,
        ).strip()

    def install(self, failures):
        return subprocess.run(
            ["bash", str(self.script), str(self.target)], text=True, capture_output=True,
            env={**self.env, "FAILURES": str(failures)}, timeout=30,
        )

    def test_transient_failure_then_reuse_offline(self):
        result = self.install(2)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.repo = self.target / "upstream"
        self.assertEqual(result.stdout.strip(), str(self.repo / "rattle"))
        self.assertEqual(self.git("rev-parse", "HEAD"), self.commit)
        self.assertEqual(self.git("rev-parse", "--is-shallow-repository"), "true")
        self.assertNotIn("promisor", self.git("config", "--local", "--list"))
        self.archive.unlink()
        self.assertEqual(self.install(3).returncode, 0)
        self.assertEqual(self.fetches.read_text().splitlines(), ["fetch"] * 3)

    def test_exhaustion_leaves_no_install(self):
        result = self.install(3)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("after three attempts", result.stderr)
        self.assertEqual(self.fetches.read_text().splitlines(), ["fetch"] * 3)
        self.assertFalse(self.target.exists())
        self.assertFalse(list(self.root.glob(".install.rattle-setup.*")))

    def test_bad_archive_is_terminal(self):
        self.archive.write_bytes(b"corrupt")
        result = self.install(0)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("archive SHA-256 mismatch", result.stderr)
        self.assertEqual(self.fetches.read_text().splitlines(), ["fetch"])
        self.assertFalse(self.target.exists())
