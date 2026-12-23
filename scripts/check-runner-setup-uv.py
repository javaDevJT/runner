#!/usr/bin/env python3
"""Run pinned astral-sh/setup-uv against an offline Rattle workflow."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile
from zipfile import ZipFile

from runner_fixture import (
    PinnedAction, Server, checked_candidate, download_actions, download_verified, expression,
    link_or_copy, mapping, run_fixture_job,
)

SETUP_UV = PinnedAction(
    "astral-sh/setup-uv", "68559e99cc807c1eb7e9238fd43a15bba460eec2",
    "60f1994d3092054a5d8f1560e67359c2690dc326be103cf218f76c72b11a68af",
)
UV_VERSION = "0.11.7"
PYTHON_VERSION = "3.13"
UV_ARCH = "x86_64"
UV_WHEEL = (
    "https://files.pythonhosted.org/packages/83/eb/4e1557daf6693cb446ed28185664ad6682fd98c6dbac9e433cbc35df450a/"
    "uv-0.11.7-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl"
)
UV_SHA256 = "4e4d5e31bea86e1b6e0f5a0f95e14e80018e6f6c0129256d2915a4b3d793644d"


def run_listener(listener, archives, wheel, server, timeout):
    source = listener.resolve().parent.parent
    with tempfile.TemporaryDirectory(prefix="runner-setup-uv-") as temporary:
        root = Path(temporary) / "runner"
        shutil.copytree(source, root, copy_function=link_or_copy)
        workspace = root / "_work/demo/demo"
        workspace.mkdir(parents=True, exist_ok=True)

        tool_dir = root / "_work/_tool/uv" / UV_VERSION / UV_ARCH
        tool_dir.mkdir(parents=True)
        uv_tool = tool_dir / "uv"
        with ZipFile(wheel) as files:
            for name in ("uv", "uvx"):
                tool = tool_dir / name
                with files.open(f"uv-{UV_VERSION}.data/scripts/{name}") as source_file, tool.open("xb") as target:
                    shutil.copyfileobj(source_file, target)
                tool.chmod(0o755)
        (tool_dir.parent / f"{UV_ARCH}.complete").touch()

        setup = {
            "type": 4, "id": "00000000-0000-0000-0000-000000000001",
            "contextName": "setup", "displayName": "Set up uv",
            "condition": "success()", "reference": SETUP_UV.reference(),
            "inputs": mapping(**{
                "version": UV_VERSION,
                "python-version": PYTHON_VERSION,
                "enable-cache": "false",
            }),
        }
        verify = {
            "type": 4, "id": "00000000-0000-0000-0000-000000000002",
            "contextName": "verify", "displayName": "Verify setup-uv output",
            "condition": "success()", "reference": {"type": 3},
            "inputs": mapping(script=(
                "set -eu\n"
                'test "$SETUP_UV_VERSION" = "$EXPECTED_UV_VERSION"\n'
                'test "$SETUP_UV_PATH" = "$EXPECTED_UV_PATH"\n'
                'test "$SETUP_PYTHON_VERSION" = "$EXPECTED_PYTHON_VERSION"\n'
                'test "$UV_PYTHON" = "$EXPECTED_PYTHON_VERSION"\n'
                'resolved="$(command -v uv)"\n'
                'test "$(command -v uvx)" = "${EXPECTED_UV_PATH}x"\n'
                'test "$resolved" = "$EXPECTED_UV_PATH"\n'
                'case "$(uv --version)" in "uv $EXPECTED_UV_VERSION "*) ;; *) exit 1 ;; esac\n'
                'case "$(uvx --version)" in "uvx $EXPECTED_UV_VERSION "*) ;; *) exit 1 ;; esac\n'
                'relative="${resolved#"$RUNNER_TOOL_CACHE"/}"\n'
                'printf "uv=%s\\nuvx=%s\\nresolved=%s\\noutput=%s\\npython=%s\\n" '
                '"$(uv --version)" "$(uvx --version)" "$relative" '
                '"$SETUP_UV_VERSION" "$SETUP_PYTHON_VERSION" > setup-uv.txt\n'
            ), shell="bash"),
            "environment": mapping(
                SETUP_UV_VERSION=expression("steps.setup.outputs.uv-version"),
                SETUP_UV_PATH=expression("steps.setup.outputs.uv-path"),
                SETUP_PYTHON_VERSION=expression("steps.setup.outputs.python-version"),
                EXPECTED_UV_VERSION=UV_VERSION,
                EXPECTED_UV_PATH=str(uv_tool),
                EXPECTED_PYTHON_VERSION=PYTHON_VERSION,
            ),
        }
        server.reset(
            [setup, verify], archives=archives,
            jobOutputs=mapping(
                uv_version=expression("steps.setup.outputs.uv-version"),
                uv_path=expression("steps.setup.outputs.uv-path"),
                python_version=expression("steps.setup.outputs.python-version"),
            ),
        )
        run_fixture_job(
            root, server, timeout, f"{listener}/setup-uv",
            environment={
                # Refuse action downloads through the toolkit HTTP client.
                "UV_OFFLINE": "true",
                "HTTPS_PROXY": "http://127.0.0.1:1",
                "https_proxy": "http://127.0.0.1:1",
            },
        )
        if server.complete.get("conclusion") != "succeeded":
            raise RuntimeError(f"{listener}: job concluded {server.complete.get('conclusion')}; "
                               f"steps {server.complete.get('stepResults')}")

        report = workspace / "setup-uv.txt"
        if not report.is_file():
            raise RuntimeError(f"{listener}: follow-up step did not write its report")
        trace = report.read_text()
        expected_trace = (
            f"uv=uv {UV_VERSION} (x86_64-unknown-linux-gnu)\n"
            f"uvx=uvx {UV_VERSION} (x86_64-unknown-linux-gnu)\n"
            f"resolved=uv/{UV_VERSION}/{UV_ARCH}/uv\n"
            f"output={UV_VERSION}\n"
            f"python={PYTHON_VERSION}\n"
        )
        outputs = server.complete.get("outputs", {})
        selected = {name: outputs.get(name, {}).get("value") for name in ("uv_version", "uv_path", "python_version")}
        expected_outputs = {
            "uv_version": UV_VERSION,
            "uv_path": str(uv_tool),
            "python_version": PYTHON_VERSION,
        }
        if trace != expected_trace or selected != expected_outputs:
            raise AssertionError(f"{listener}: expected setup-uv evidence {expected_trace!r} and "
                                 f"{expected_outputs!r}, observed {trace!r} and {selected!r}")
        selected["uv_path"] = str(uv_tool.relative_to(root / "_work/_tool"))
        return {"outputs": selected, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args()
    listener = checked_candidate(parser, args)

    with tempfile.TemporaryDirectory(prefix="setup-uv-action-") as temporary, Server() as server:
        archives = download_actions(temporary, SETUP_UV)
        wheel = Path(temporary) / "uv.whl"
        download_verified(wheel, UV_WHEEL, UV_SHA256)
        result = run_listener(listener, archives, wheel, server, args.timeout)
    print(json.dumps({"case": "remote-astral-sh-setup-uv", "commit": SETUP_UV.commit,
                      "passed": True, "uv_version": UV_VERSION, "python_version": PYTHON_VERSION,
                      **result}, sort_keys=True))


if __name__ == "__main__":
    main()
