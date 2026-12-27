#!/usr/bin/env python3
"""Run actions-commons as a remote composite against loopback Launch and archive services."""

import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile

from runner_candidate import run_candidate_job
from runner_fixture import (
    COMMONS, PinnedAction, Server, action_step as step, checked_candidate, download_actions, expression,
    link_or_copy, mapping, run_fixture_job,
)


SETUP_GO = PinnedAction(
    "actions/setup-go", "d8cbb8045d7f43706b9177cceb36c1f91a6644d5",
    "29e050c38cba0651fe5a2e81eda920bb5ce140f587affa7835507b622f7414d8", "7.1.0",
)
SETUP_JAVA = PinnedAction(
    "actions/setup-java", "d1374f8ac74474200d16ef8ecee22c7ae7a51880",
    "cd5d0975fcae1dbbb407e61a50e3f3b87827403f0504bffab82e0d7f9c0f8b2f", "6.0.0",
)
SETUP_PYTHON = PinnedAction(
    "actions/setup-python", "6d4fd22b20465ccc0f7354476588e8df7c9ca0e0",
    "f8957c701bb6648d362eb6bbe03a2a35e6410093ea7098a7c2100cb3412965bd", "7.1.0",
)
# The pinned Python composite prepares this action before checking uv-lock.
COMMONS_UV = PinnedAction(
    "astral-sh/setup-uv", "36300bab3f61b84e19f32b6bd26b7897f3c7e951",
    "30226042e020e2bfcabd7b9404896c99d0da6d9b59c8a702200b25754a4a9d8d", "1.0.0",
)
TOOL_ACTIONS = (SETUP_GO, SETUP_JAVA, SETUP_PYTHON, COMMONS_UV)
GO_VERSION = "1.27.4"
JAVA_VERSION = "25.0.5"
PYTHON_VERSION = ".".join(map(str, sys.version_info[:3]))


def job_steps():
    first = step(1, "seed", {"type": 3}, shell="bash", script=r"""set -eu
cat > "$RUNNER_TEMP/raw.json" <<'REPORT'
[{"RuleID":"fixture","File":"example.txt","StartLine":5,"Secret":"synthetic-private-field"}]
REPORT
""")
    prepare = step(2, "sanitize", COMMONS.reference("actions/prepare-report"),
                   raw_report_path=expression("format('{0}/raw.json', runner.temp)"),
                   summary_path=expression("format('{0}/summary.json', runner.temp)"),
                   sarif_path=expression("format('{0}/report.sarif', runner.temp)"),
                   source_sha=COMMONS.commit, scanner_outcome="success")
    verify = step(3, "verify", {"type": 3}, shell="bash", script=r"""set -eu
test "$SUMMARY" = "$RUNNER_TEMP/summary.json"
test "$SARIF" = "$RUNNER_TEMP/report.sarif"
cp "$SUMMARY" summary.json
cp "$SARIF" report.sarif
""")
    verify["environment"] = mapping(SUMMARY=expression("steps.sanitize.outputs.summary_path"),
                                    SARIF=expression("steps.sanitize.outputs.sarif_path"))
    return [first, prepare, verify]


def run_listener(listener, archives, timeout):
    with tempfile.TemporaryDirectory(prefix="runner-commons-") as temporary, Server() as server:
        root = Path(temporary) / "runner"
        shutil.copytree(listener.parent.parent, root, copy_function=link_or_copy)
        server.reset(job_steps(), archives=archives,
                     jobOutputs=mapping(status=expression("steps.sanitize.outputs.scan_status"),
                                        count=expression("steps.sanitize.outputs.finding_count")))
        output = run_fixture_job(root, server, timeout, f"{listener}/commons", github_url="https://github.com/acme/demo")
        result = server.complete
        if result["conclusion"] != "succeeded":
            raise RuntimeError(f"{listener} commons job failed: {result.get('stepResults')}, calls {server.calls}, {output}")
        outputs = {name: item["value"] for name, item in result["outputs"].items()}
        if outputs != {"status": "findings", "count": "1"}:
            raise AssertionError(f"{listener} returned unexpected composite outputs {outputs}")
        workspace = root / "_work/demo/demo"
        summary = json.loads((workspace / "summary.json").read_text())
        sarif = json.loads((workspace / "report.sarif").read_text())
        if "synthetic-private-field" in json.dumps([summary, sarif]):
            raise AssertionError("unsanitized test field in shared action output")
        expected = [{"rule_id": "fixture", "file": "example.txt", "start_line": 5}]
        if (summary["findings"] != expected or summary["source_sha"] != COMMONS.commit
                or sarif["runs"][0]["results"][0]["ruleId"] != "fixture"):
            raise AssertionError("unexpected summary or SARIF evidence")
        return outputs, summary, sarif


def seed_tool(cache, name, version, program, probe=None):
    home = cache / name / version / "x64"
    (home / "bin").mkdir(parents=True)
    (home.parent / "x64.complete").touch()
    binary = home / "bin" / program
    if probe is None:
        binary.symlink_to(sys.executable)
    else:
        binary.write_text("#!/bin/sh\nset -eu\n" + probe)
        binary.chmod(0o755)
    return home


def tool_steps(root):
    # Run the pinned composites and their upstream Node actions. The Go and
    # JDK cache entries answer version and path queries only. No compiler
    # installation, package download or build belongs to this test.
    workspace = root / "_work/demo/demo"
    project = workspace / "sample project"
    project.mkdir(parents=True)
    (project / "go.mod").write_text(f"module example.invalid/fixture\n\ngo {GO_VERSION}\n")
    (project / "go.sum").touch()
    (project / "pom.xml").write_text("<project/>\n")
    cache = root / "_work/_tool"
    go = seed_tool(cache, "go", GO_VERSION, "go", r"""
case "$*" in
    version) echo "go version go@VERSION@ linux/amd64" ;;
    env) printf 'GOARCH="amd64"\nGOOS="linux"\nGOPATH="%s/go"\n' "$HOME" ;;
    "env GOPATH") echo "$HOME/go" ;;
    "env -json") printf '{"GOPATH":"%s/go","GOOS":"linux","GOARCH":"amd64","GOVERSION":"go@VERSION@"}\n' "$HOME" ;;
    *) exit 2 ;;
esac
""".replace("@VERSION@", GO_VERSION))
    jdk = seed_tool(cache, "Java_Temurin-Hotspot_jdk", JAVA_VERSION, "java",
                    f'test "$1" = -version\necho "openjdk version {JAVA_VERSION}" >&2\n')
    python = seed_tool(cache, "Python", PYTHON_VERSION, "python")
    verify = step(4, "verify", {"type": 3}, shell="bash", script=r"""set -euo pipefail
test "$(command -v go)" = "$EXPECTED_GO/bin/go"
test "$(go version)" = "go version go$EXPECTED_GO_VERSION linux/amd64"
test "$JAVA_HOME" = "$EXPECTED_JDK"
test "$JAVA_HOME_25_X64" = "$EXPECTED_JDK"
test "$(command -v java)" = "$EXPECTED_JDK/bin/java"
test "$(java -version 2>&1)" = "openjdk version $EXPECTED_JAVA_VERSION"
test "$pythonLocation" = "$EXPECTED_PYTHON"
test "$Python3_ROOT_DIR" = "$EXPECTED_PYTHON"
test "$(command -v python)" = "$EXPECTED_PYTHON/bin/python"
test "$(python -c 'import platform; print(platform.python_version())')" = "$EXPECTED_PYTHON_VERSION"
printf 'ready=true\n' >> "$GITHUB_OUTPUT"
""")
    verify["environment"] = mapping(EXPECTED_GO=str(go), EXPECTED_GO_VERSION=GO_VERSION,
                                    EXPECTED_JDK=str(jdk), EXPECTED_JAVA_VERSION=JAVA_VERSION,
                                    EXPECTED_PYTHON=str(python), EXPECTED_PYTHON_VERSION=PYTHON_VERSION)
    return [
        step(1, "golang", COMMONS.reference("actions/setup-go"), module_dir=project.name),
        step(2, "jdk", COMMONS.reference("actions/setup-jdk"), java_version=JAVA_VERSION,
             working_directory=project.name, cache_dependencies="false"),
        step(3, "cpython", COMMONS.reference("actions/setup-python"), python_version=PYTHON_VERSION,
             working_directory=project.name),
        verify,
    ]


def run_tool_job(listener, archives, timeout):
    with tempfile.TemporaryDirectory(prefix="runner-tool-setup-") as temporary, Server() as server:
        root = Path(temporary) / "runner"
        shutil.copytree(listener.parent.parent, root, copy_function=link_or_copy)
        server.reset(tool_steps(root), archives=archives,
                     jobOutputs=mapping(ready=expression("steps.verify.outputs.ready")))
        server.action_paths.update((pin.repository, pin.commit, "") for pin in TOOL_ACTIONS)
        # Observe the real Node entrypoints without changing the pinned archives.
        probe = Path(temporary) / "executed.cjs"
        probe.write_text("""
const name = process.env.GITHUB_ACTION_REPOSITORY
if (name === 'astral-sh/setup-uv') {
  require('node:fs').appendFileSync(__filename + '.log', 'unexpected-uv\\n')
  process.exit(1)
}
if (['actions/setup-go', 'actions/setup-java', 'actions/setup-python'].includes(name)) {
  require('node:fs').appendFileSync(__filename + '.log', name + '\\n')
}
""")
        log = run_fixture_job(root, server, timeout, f"{listener}/tool-setup",
                              github_url="https://github.com/acme/demo",
                              environment={"NODE_OPTIONS": f'--require="{probe}"',
                                           # Empty wins over an invalid lower-priority setting.
                                           "RUNNER_TOOL_CACHE": "", "RUNNER_TOOLSDIRECTORY": "/"})
        result = server.complete
        if result["conclusion"] != "succeeded":
            raise RuntimeError(f"tool setup failed: {result.get('stepResults')}, calls {server.calls}, {log}")
        if result.get("outputs", {}).get("ready", {}).get("value") != "true":
            raise AssertionError("setup actions did not propagate their tool paths and environment")
        executed = set(Path(str(probe) + ".log").read_text().splitlines())
        if executed != {SETUP_GO.repository, SETUP_JAVA.repository, SETUP_PYTHON.repository}:
            raise AssertionError("prepared actions did not respect the Commons step conditions")


def run_compiler_job(listener, archives, timeout, go_root, jdk_root):
    """Use pinned setup actions with real local compilers and no project dependencies."""
    with tempfile.TemporaryDirectory(prefix="runner-compilers-") as temporary, Server() as server:
        root = Path(temporary) / "runner"
        shutil.copytree(listener.parent.parent, root, copy_function=link_or_copy)
        cache = root / "_work/_tool"
        for home, name, version, command in (
            (go_root, "go", GO_VERSION, "go"),
            (jdk_root, "Java_Temurin-Hotspot_jdk", JAVA_VERSION, "javac"),
        ):
            if not (home / "bin" / command).is_file():
                raise ValueError(f"missing {command} in the selected compiler tree")
            target = cache / name / version / "x64"
            target.parent.mkdir(parents=True)
            shutil.copytree(home.resolve(strict=True), target, symlinks=True)
            (target.parent / "x64.complete").touch()
        seed_tool(cache, "Python", PYTHON_VERSION, "python")
        verify = step(4, "verify", {"type": 3}, shell="bash", script=r"""set -euo pipefail
test "$GO_SELECTED" = "$GO_EXPECTED"
test "$JAVA_HOME" = "$JDK_SELECTED"
test "$JAVA_HOME" = "$RUNNER_TOOL_CACHE/Java_Temurin-Hotspot_jdk/$JDK_EXPECTED/x64"
test "$PYTHON_SELECTED" = "$PYTHON_EXPECTED"
test "$(command -v go)" = "$RUNNER_TOOL_CACHE/go/$GO_SELECTED/x64/bin/go"
test "$(command -v javac)" = "$JAVA_HOME/bin/javac"
test "$(command -v python)" = "$RUNNER_TOOL_CACHE/Python/$PYTHON_SELECTED/x64/bin/python"
test "$(go env GOVERSION)" = "go$GO_SELECTED"
printf 'module example.invalid/probe\n\ngo %s\n' "$GO_SELECTED" > go.mod
cat > probe_test.go <<'GO'
package probe
import ("os"; "testing")
func TestEnvironment(t *testing.T) {
    if os.Getenv("RUNNER_OS") != "Linux" { t.Fatal("runner OS") }
}
GO
go test -count=1 ./...
cat > Probe.java <<'JAVA'
class Probe {
    public static void main(String[] args) {
        if (Runtime.version().feature() != 25) throw new AssertionError("wrong JDK");
        System.out.println(System.getenv("RUNNER_ARCH"));
    }
}
JAVA
javac Probe.java
test "$(java Probe)" = X64
python - <<'PY'
import os, platform, unittest
class TestSelected(unittest.TestCase):
    def test_version(self):
        self.assertEqual(platform.python_version(), os.environ["PYTHON_SELECTED"])
unittest.main()
PY
printf 'built=yes\n' >> "$GITHUB_OUTPUT"
""")
        verify["environment"] = mapping(
            GO_EXPECTED=GO_VERSION, JDK_EXPECTED=JAVA_VERSION, PYTHON_EXPECTED=PYTHON_VERSION,
            GO_SELECTED=expression("steps.golang.outputs.go-version"),
            JDK_SELECTED=expression("steps.jdk.outputs.path"),
            PYTHON_SELECTED=expression("steps.cpython.outputs.python-version"))
        steps = [
            step(1, "golang", SETUP_GO.reference(), **{"go-version": GO_VERSION, "cache": "false", "token": ""}),
            step(2, "jdk", SETUP_JAVA.reference(), **{"java-version": JAVA_VERSION,
                                                       "distribution": "temurin", "token": ""}),
            step(3, "cpython", SETUP_PYTHON.reference(), **{"python-version": PYTHON_VERSION, "token": ""}),
            verify,
        ]
        server.reset(steps, archives={pin: archives[pin] for pin in (SETUP_GO, SETUP_JAVA, SETUP_PYTHON)},
                     jobOutputs=mapping(built=expression("steps.verify.outputs.built")))
        log = run_fixture_job(root, server, timeout, "installed compilers", github_url="https://github.com/acme/demo",
                              environment={"GOTOOLCHAIN": "local", "GOENV": "off", "GOPROXY": "off", "GOMAXPROCS": "2",
                                           "GOMEMLIMIT": "768MiB", "JAVA_TOOL_OPTIONS": "-XX:ActiveProcessorCount=2"})
        result = server.complete
        if result["conclusion"] != "succeeded" or result.get("outputs", {}).get("built", {}).get("value") != "yes":
            raise RuntimeError(f"compiler checks failed: {result.get('stepResults')}, {log}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=90)
    parser.add_argument("--compiler-roots", type=Path, nargs=2, metavar=("GO", "JDK"),
                        help=f"also run real builds with local Go {GO_VERSION} and Temurin {JAVA_VERSION} roots")
    args = parser.parse_args()
    listener = checked_candidate(parser, args)
    with tempfile.TemporaryDirectory(prefix="runner-commons-source-") as temporary:
        archives = download_actions(temporary, COMMONS, *TOOL_ACTIONS)
        result = run_listener(listener, {COMMONS: archives[COMMONS]}, args.timeout)
        run_tool_job(listener, archives, args.timeout)
        for transport in ("oci-archive", "registry"):
            evidence = run_candidate_job(listener, archives[COMMONS], args.timeout, transport)
            print(json.dumps({"case": f"commons-candidate-{transport}", "commit": COMMONS.commit,
                              "passed": True, **evidence}))
        if args.compiler_roots:
            run_compiler_job(listener, archives, args.timeout, *args.compiler_roots)
    print(json.dumps({"case": "remote-actions-commons-prepare-report", "passed": True, "commit": COMMONS.commit,
                      "outputs": result[0]}))
    print(json.dumps({"case": "remote-actions-commons-tool-setup", "passed": True, "commit": COMMONS.commit,
                      "actions": {pin.repository: pin.commit for pin in TOOL_ACTIONS}}))
    if args.compiler_roots:
        print(json.dumps({"case": "remote-installed-compilers", "passed": True, "go": GO_VERSION,
                          "jdk": JAVA_VERSION, "python": PYTHON_VERSION}))


if __name__ == "__main__":
    main()
