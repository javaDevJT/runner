#!/usr/bin/env python3
"""Run the pinned Docker Metadata action and verify its downstream outputs offline."""

import argparse
import json
from pathlib import Path
import secrets
import shutil
import tempfile
from urllib.parse import urlsplit

from runner_fixture import (
    LaunchFixture, PinnedAction, Server, checked_candidate, download_actions, expression, link_or_copy, mapping,
    run_fixture_job,
)


METADATA = PinnedAction(
    "docker/metadata-action", "c299e40c65443455700f0fdfc63efafe5b349051",
    "d32816f7fa2a2b3d56106370a589f9966f26f74d313f6a3fcfbf7d1da658ee48",
)
API_PATH = "/api/v3/repos/acme/demo"
FIXTURE_SHA = "0123456789abcdef0123456789abcdef01234567"
IMAGE = "ghcr.io/acme/demo"
EXPECTED_TAGS = {
    f"{IMAGE}:fixture",
    f"{IMAGE}:sha-0123456",
    f"{IMAGE}:stable",
}
EXPECTED_TAG_NAMES = {tag.removeprefix(f"{IMAGE}:") for tag in EXPECTED_TAGS}
REQUIRED_LABELS = {
    "io.example.runner.fixture=metadata-action",
    "org.opencontainers.image.title=runner metadata fixture",
    "org.opencontainers.image.source=https://github.com/acme/demo",
    f"org.opencontainers.image.revision={FIXTURE_SHA}",
}


class MetadataFixture(LaunchFixture):
    """Return public-looking repository metadata from a local-only API endpoint."""

    def route(self):
        request = urlsplit(self.path)
        if self.command == "GET" and request.path == API_PATH:
            if request.query:
                raise AssertionError("unexpected GitHub repository query")
            if self.headers.get("Authorization") != f"token {self.server.github_token}":
                raise AssertionError("metadata action did not use the fixture GitHub token")
            self.server.calls.append((self.command, request.path))
            self.reply(200, {
                "id": 4242,
                "name": "demo",
                "full_name": "acme/demo",
                "description": "Synthetic image metadata fixture",
                "html_url": "https://github.com/acme/demo",
                "default_branch": "main",
                "private": False,
                "license": {"key": "mit", "name": "MIT License", "spdx_id": "MIT"},
            })
        else:
            super().route()


def steps(origin):
    tags = "\n".join([
        "type=ref,event=branch",
        "type=sha,prefix=sha-",
        "type=raw,value=stable",
    ])
    metadata = {
        "type": 4,
        "id": "00000000-0000-0000-0000-000000000001",
        "name": "metadata",
        "contextName": "metadata",
        "displayName": "Generate image metadata",
        "condition": "success()",
        "reference": METADATA.reference(),
        "inputs": mapping(
            context="workflow",
            images=IMAGE,
            tags=tags,
            flavor="latest=false",
            labels="io.example.runner.fixture=metadata-action\norg.opencontainers.image.title=runner metadata fixture",
            **{"github-token": expression("github.token")},
        ),
        # Keep every GitHub API request on the synthetic loopback fixture.
        "environment": mapping(GITHUB_API_URL=f"{origin}/api/v3"),
    }
    verify_script = r"""set -eu
test "$(printf '%s\n' "$TAGS" | LC_ALL=C sort)" = "$EXPECTED_TAGS"
test "$(printf '%s\n' "$TAG_NAMES" | LC_ALL=C sort)" = "$EXPECTED_NAMES"
while IFS= read -r label; do
  printf '%s\n' "$LABELS" | grep -Fqx -- "$label"
done <<< "$EXPECTED_LABELS"
"""
    verify = {
        "type": 4,
        "id": "00000000-0000-0000-0000-000000000002",
        "name": "verify",
        "contextName": "verify",
        "displayName": "Consume metadata outputs",
        "condition": "success()",
        "reference": {"type": 3},
        "inputs": mapping(shell="bash", script=verify_script),
        "environment": mapping(
            TAGS=expression("steps.metadata.outputs.tags"),
            TAG_NAMES=expression("steps.metadata.outputs.tag-names"),
            LABELS=expression("steps.metadata.outputs.labels"),
            EXPECTED_TAGS="\n".join(sorted(EXPECTED_TAGS)),
            EXPECTED_NAMES="\n".join(sorted(EXPECTED_TAG_NAMES)),
            EXPECTED_LABELS="\n".join(sorted(REQUIRED_LABELS)),
        ),
    }
    return [metadata, verify]


def github_context(origin):
    event = {
        "commits": [{"id": FIXTURE_SHA, "timestamp": "2025-01-02T03:04:05Z"}],
        "repository": {"full_name": "acme/demo", "default_branch": "main"},
    }
    github = [
        {"k": "repository", "v": "acme/demo"},
        {"k": "sha", "v": FIXTURE_SHA},
        {"k": "ref", "v": "refs/heads/fixture"},
        {"k": "event_name", "v": "push"},
        {"k": "api_url", "v": f"{origin}/api/v3"},
        {"k": "server_url", "v": origin},
        # The runner writes this JSON string to GITHUB_EVENT_PATH. Supplying the
        # commit timestamp prevents the action from looking up the commit date.
        {"k": "event", "v": json.dumps(event, separators=(",", ":"))},
    ]
    return {
        "github": {"t": 2, "d": github},
        **{key: {"t": 2, "d": []} for key in ("vars", "matrix", "inputs", "strategy", "needs")},
    }


def normalized(value):
    return {line for line in value.splitlines() if line}


def run_listener(listener, archives, timeout):
    with tempfile.TemporaryDirectory(prefix="runner-docker-metadata-") as temporary, Server(MetadataFixture) as server:
        root = Path(temporary) / "runner"
        shutil.copytree(listener.parent.parent, root, copy_function=link_or_copy)
        server.github_token = secrets.token_hex(24)
        server.reset(
            steps(server.origin),
            variables={"system.github.token": {"value": server.github_token, "isSecret": True}},
            archives=archives,
            contextData=github_context(server.origin),
            jobOutputs=mapping(
                tags=expression("steps.metadata.outputs.tags"),
                labels=expression("steps.metadata.outputs.labels"),
                tag_names=expression("steps.metadata.outputs.tag-names"),
            ),
        )
        try:
            run_fixture_job(root, server, timeout, "docker-metadata", github_url=server.origin + "/acme/demo")
        except (AssertionError, RuntimeError) as exc:
            raise AssertionError(f"Docker Metadata listener failed ({type(exc).__name__})") from None

        if server.complete.get("conclusion") != "succeeded":
            failures = [i for i, result in enumerate(server.complete.get("stepResults", []))
                        if result.get("conclusion") == "failed"]
            raise AssertionError(f"Docker Metadata job failed at record indices {failures}")
        if server.calls.count(("GET", API_PATH)) != 1:
            raise AssertionError("metadata action did not use exactly one loopback repository API request")
        api_calls = [(method, path) for method, path in server.calls if path.startswith("/api/")]
        if api_calls != [("GET", API_PATH)]:
            raise AssertionError("metadata action made unexpected API requests")

        outputs = server.complete.get("outputs", {})
        if normalized(outputs.get("tags", {}).get("value", "")) != EXPECTED_TAGS:
            raise AssertionError("metadata job tag output mismatch")
        if normalized(outputs.get("tag_names", {}).get("value", "")) != EXPECTED_TAG_NAMES:
            raise AssertionError("metadata job tag-name output mismatch")
        labels = outputs.get("labels", {}).get("value", "")
        if not REQUIRED_LABELS <= normalized(labels):
            raise AssertionError("metadata job label output mismatch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args()
    listener = checked_candidate(parser, args)
    with tempfile.TemporaryDirectory(prefix="runner-docker-metadata-source-") as temporary:
        run_listener(listener, download_actions(temporary, METADATA), args.timeout)
    print(json.dumps({"case": "remote-actions-docker-metadata", "passed": True}))


if __name__ == "__main__":
    main()
