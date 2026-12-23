#!/usr/bin/env python3
"""Exercise Linux configuration compatibility without contacting GitHub."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def make_layout(source_root, destination):
    destination.mkdir(parents=True)
    (destination / "bin").mkdir()
    shutil.copy2(source_root / "bin/Runner.Listener", destination / "bin/Runner.Listener")
    for name in ["config.sh", "run.sh", "svc.sh"]:
        shutil.copy2(source_root / name, destination / name)
    external = source_root / "externals"
    if external.exists():
        (destination / "externals").symlink_to(external, target_is_directory=True)
    return destination


def rsa_parameters(node):
    script = r"""
const crypto = require('node:crypto');
const {privateKey} = crypto.generateKeyPairSync('rsa', {modulusLength: 2048});
const jwk = privateKey.export({format: 'jwk'});
const base64 = value => Buffer.from(value, 'base64url').toString('base64');
process.stdout.write(JSON.stringify({
  modulus: base64(jwk.n), exponent: base64(jwk.e), d: base64(jwk.d),
  p: base64(jwk.p), q: base64(jwk.q), dp: base64(jwk.dp), dq: base64(jwk.dq),
  inverseQ: base64(jwk.qi),
}));
"""
    return subprocess.check_output([node, "-e", script], text=True)


def expect_failure(command, text, environment):
    result = subprocess.run(command, env=environment, text=True, capture_output=True, check=False)
    assert result.returncode != 0, (command, result.stdout, result.stderr)
    assert text in result.stderr, (command, result.stdout, result.stderr)


def check_service_unit(root):
    # Redirect installation in a disposable copy. Never call the host's systemctl.
    root = root.resolve()
    source = (root / "svc.sh").read_text()
    unit_dir = 'UNIT_DIR="/etc/systemd/system"'
    if source.count(unit_dir) != 1:
        raise AssertionError("could not isolate the service unit directory")
    installer = root / "install-test.sh"
    installer.write_text(source.replace(unit_dir, 'UNIT_DIR="$RUNNER_ROOT"'))
    harness = """
id() { if [[ $# == 1 ]]; then echo 0; else echo 1001; fi; }
systemctl() { printf '%s\\n' "$*" >> "$RUNNER_ROOT/service-calls"; }
source "$1" install runner
"""
    command = ["bash", "-c", harness, "test"]
    subprocess.run([*command, installer], check=True, capture_output=True)
    unit, = root.glob("actions.runner.*.service")
    lines = unit.read_text().splitlines()
    assert f"WorkingDirectory={root}" in lines, lines
    assert f'ExecStart="{root}/run.sh"' in lines, lines
    assert "User=runner" in lines
    assert (root / "service-calls").read_text().splitlines() == ["daemon-reload", f"enable {unit.name}"]
    for name in ("trailing ", "trailing\n", "line\nbreak", 'double"quote', r"back\slash", "unit%i", "$HOME"):
        invalid = root / name
        invalid.mkdir()
        script = invalid / installer.name
        shutil.copy2(installer, script)
        expect_failure([*command, script], "package path contains unsupported characters", os.environ)


def main():
    runner = Path(sys.argv[1]).resolve()
    source_root = runner.parent.parent
    bundled_node = source_root / "externals/node24/bin/node"
    node = str(bundled_node) if bundled_node.is_file() else shutil.which("node")
    assert node, "Node.js is required to exercise the migration importer"
    process_environment = os.environ.copy()
    process_environment["RUNNER_ALLOW_RUNASROOT"] = "1"

    with tempfile.TemporaryDirectory(prefix="rattle-config-smoke-") as directory:
        root = make_layout(source_root, Path(directory) / "migrated runner")
        (root / ".runner").write_text(json.dumps({
            "AgentId": 45,
            "AgentName": "local-config-fixture",
            "GitHubUrl": "https://github.com/acme/demo",
            "ServerUrl": "https://actions.example.invalid/tfs/",
            "PoolId": 42,
            "UseRunnerAdminFlow": False,
            "MonitorSocketAddress": "127.0.0.1:38501",
            "WorkFolder": "_work",
        }))
        (root / ".credentials").write_text(json.dumps({
            "Scheme": "OAuth",
            "Data": {
                "clientId": "fixture-client",
                "authorizationUrl": "https://actions.example.invalid/authorize",
            },
        }))
        (root / ".credentials_rsaparams").write_text(rsa_parameters(node))
        # Optional sidecars do not expand the file allowlist. No state
        # may be committed before both credential records are decoded.
        alternate = root / ".credentials_migrated"
        alternate.symlink_to(".credentials")
        expect_failure([root / "config.sh", "migrate"], "invalid existing runner configuration file",
                       process_environment)
        alternate.unlink()
        alternate.write_text('{"Scheme":"OAuth","Data":"fixture-never-print"')
        rejected = subprocess.run([root / "config.sh", "migrate"], cwd=root, env=process_environment,
                                  text=True, capture_output=True)
        assert rejected.returncode != 0 and "invalid JIT credential file" in rejected.stderr
        assert "fixture-never-print" not in rejected.stdout + rejected.stderr
        assert not (root / ".runner-rattle").exists()
        alternate.write_text(json.dumps({"Scheme": "OAuth", "Data": {
            "clientId": "migrated-client", "authorizationUrl": "https://broker.example.invalid/oauth",
            "authorizationUrlV2": "https://broker.example.invalid/alternate",
            "EnableAuthMigrationByDefault": "true",
        }}))
        (root / ".runner_migrated").write_text(json.dumps({
            "AgentId": 9007199254740993, "AgentName": "alternate",
            "ServerUrlV2": "https://broker.example.invalid/", "UseV2Flow": True,
        }))
        marker = root / "must-not-execute"
        original_path = "/opt/old-runner/bin:/usr/bin:/bin"
        dot_env_path = "/opt/dot-env/bin:/usr/bin:/bin"
        (root / ".path").write_text(original_path + "\n")
        (root / ".env").write_text(
            f"JAVA_HOME=/opt/legacy-java\nCUSTOM_LITERAL=$(touch {marker})\nPATH={dot_env_path}\n"
        )

        migrated = subprocess.run([root / "config.sh", "migrate"], cwd=root, env=process_environment, text=True,
                                  capture_output=True, check=False)
        assert migrated.returncode == 0, (migrated.stdout, migrated.stderr)
        settings = json.loads((root / ".runner-rattle/settings.json").read_text())
        assert settings["id"] == 45 and settings["client_id"] == "migrated-client"
        assert "authorization_url_v2" not in settings
        trial = settings["migrated"]
        assert trial["name"] == "alternate" and trial["id"] == 9007199254740993
        assert trial["client_id"] == "migrated-client" and "authorization_url_v2" not in trial
        assert trial["environment"] == settings["environment"]
        assert trial["service_path"] == settings["service_path"]
        persisted_environment = settings["environment"]
        assert persisted_environment["JAVA_HOME"] == "/opt/legacy-java"
        assert persisted_environment["CUSTOM_LITERAL"] == f"$(touch {marker})"
        # .path is a full service-only snapshot; .env PATH overrides it in every mode.
        assert settings["service_path"] == original_path
        assert settings["monitor_socket_address"] == "127.0.0.1:38501"
        assert persisted_environment["PATH"] == dot_env_path
        assert not marker.exists(), "legacy .env must be parsed as data, never sourced as shell code"

        generated = subprocess.run([root / "config.sh", "--generateServiceConfig"], cwd=root, env=process_environment,
                                   text=True, capture_output=True, check=False)
        assert generated.returncode == 0, (generated.stdout, generated.stderr)
        assert "./svc.sh" in generated.stdout
        check_service_unit(root)

        parser_root = make_layout(source_root, Path(directory) / "parser")
        expect_failure(
            [parser_root / "config.sh", "--unattended", "--labels", "🌱" * 128 + "a"],
            "Runner labels cannot exceed 256 UTF-16 code units", process_environment,
        )
        expect_failure(
            [parser_root / "config.sh", "--unattended", "--monitorsocketaddress", "192.0.2.4:80"],
            "requires an IPv4 loopback address and port", process_environment,
        )
        expect_failure(
            [parser_root / "config.sh", "--unattended", "--url", "https://github.com/acme/demo",
             "--token", "fixture-token", "--name", "linux-rattle", "--runnergroup", "default",
             "--work", "_work", "--ephemeral", "--disableupdate", "--replace", "--runasservice",
             "--auth", "OAuthAccessToken", "--no-default-labels", "--monitorsocketaddress", "127.0.0.1:38501"],
            "--no-default-labels requires at least one --labels value", process_environment,
        )
        expect_failure(
            [parser_root / "config.sh", "--unattended", "--url", "https://github.com/acme/demo",
             "--token", "fixture-token", "--labels", "custom-one,custom-two", "--no-default-labels",
             "--unknown-fixture-option"],
            "unsupported runner option --unknown-fixture-option", process_environment,
        )

        help_result = subprocess.run([root / "config.sh", "--help"], cwd=root, env=process_environment, text=True,
                                     capture_output=True, check=False)
        assert help_result.returncode == 0, (help_result.stdout, help_result.stderr)

    print("Rattle configuration smoke tests passed.")


if __name__ == "__main__":
    main()
