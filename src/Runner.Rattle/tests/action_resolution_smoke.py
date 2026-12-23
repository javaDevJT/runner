#!/usr/bin/env python3
"""Exercise action preparation and JobTelemetry over a loopback Run Service job."""

from io import BytesIO
import json
import os
from pathlib import Path
import sys
import tarfile
from urllib.parse import urlsplit

from action_manifest_smoke import action_step, archive, runner_home
from runner_fixture import LaunchFixture, PinnedAction, RESOLVE_PATH, Server, run_fixture_job


FIRST = PinnedAction("acme/directory", "1" * 40, "fixture")
SECOND = PinnedAction("acme/other", "2" * 40, "fixture")
MANIFEST = "name: prepared\ndescription: fixture\nruns:\n  using: node24\n  main: main.js\n"
PRIVATE_DETAIL = "private-service-diagnostic"


class Resolver(LaunchFixture):
    def end_headers(self):
        # Suppress the independent HTTP transport retries when exercising
        # the outer ActionManager decisions.
        if self.server.fault == "rate-limit":
            self.send_header("X-VSS-HostOfflineError", "fixture")
        super().end_headers()

    def route(self):
        server = self.server
        path = urlsplit(self.path).path
        if self.command == "POST" and path == RESOLVE_PATH and server.fault:
            server.calls.append(("POST", path))
            assert self.headers.get("Authorization") == f"Bearer {server.access_token()}"
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert body["actions"] == [{"action": SECOND.repository, "version": SECOND.commit, "path": ""}]
            if server.fault == "missing":
                self.reply(200, {"actions": {}})
            elif server.fault == "no-list":
                self.reply(200, {})
            elif server.fault == "unresolvable":
                self.reply(422, {"errors": {"key": {"message": PRIVATE_DETAIL}}})
            elif server.fault == "malformed":
                self.reply(422, {"errors": {"key": None}})
            elif server.fault == "rate-limit":
                self.reply(429, {"message": PRIVATE_DETAIL})
            else:
                raise AssertionError("unexpected service response case")
        elif self.command == "GET" and path.startswith("/archives/") and server.deny:
            server.calls.append(("GET", path))
            self.reply(403, {"message": PRIVATE_DETAIL})
        else:
            super().route()


def entry(index, ref, condition="success()"):
    result = action_step({})
    label = f"prepared_{index}"
    result.update(id=label, contextName=label, name=label, displayName=label, reference=ref, condition=condition)
    return result


def script(marker):
    return f"require('node:fs').appendFileSync('executed.txt', '{marker}');\n"


def context_data(job=None):
    contexts = {
        "github": {"t": 2, "d": [
            {"k": "repository", "v": "acme/demo"},
            {"k": "sha", "v": "9" * 40},
        ]},
        **{key: {"t": 2, "d": []} for key in ("vars", "matrix", "inputs", "strategy", "needs")},
    }
    if job is not None:
        contexts["job"] = {"t": 2, "d": [{"k": key, "v": value} for key, value in job.items()]}
    return contexts


def operation(download=False, result="succeeded"):
    payload = {"operation": "download_action" if download else "resolve_actions", "result": result}
    message = "resolve_download_actions_telemetry:" + json.dumps(payload, separators=(",", ":"))
    return {"type": "General", "message": message}


def check(listener, node, server, name, steps, archives, expected, *, fault="", deny=False,
          variable="false", switch="", conclusion="succeeded", executions="", retries=0,
          extra_variables=None, contexts=None, resolution_plan=None):
    variables = {
        "actions_batch_action_resolution": {"value": variable},
        "actions_display_helpful_actions_download_errors": {"value": "true"},
    }
    variables.update(extra_variables or {})
    server.reset(steps, archives=archives, variables=variables,
                 **({"contextData": contexts} if contexts is not None else {}))
    server.fault = fault
    server.deny = deny
    # GetDownloadInfoAsync groups on name@ref, retaining the first path.
    server.action_paths.discard((FIRST.repository, FIRST.commit, "two"))
    with runner_home(listener, node) as (root, environment):
        environment["ACTIONS_BATCH_ACTION_RESOLUTION"] = switch
        environment["_GITHUB_ACTION_DOWNLOAD_NO_BACKOFF"] = "true"
        run_fixture_job(root, server, 90, name, environment=environment, github_url="https://github.com/acme/demo",
                        resolution_plan=resolution_plan)
        marker = root / "_work/demo/demo/executed.txt"
        recorded = marker.read_text() if marker.is_file() else ""
        assert recorded == executions, (name, recorded)
    complete = server.complete
    expected_calls = len(resolution_plan) if resolution_plan is not None else int(bool(archives)) + retries
    assert server.calls.count(("POST", RESOLVE_PATH)) == expected_calls, name
    assert complete["conclusion"] == conclusion, (name, complete["conclusion"])
    assert PRIVATE_DETAIL not in json.dumps(complete)
    assert "jobTelemetry" not in complete
    if expected:
        assert complete.get("telemetry") == expected, (name, complete.get("telemetry"))
    else:
        assert "telemetry" not in complete, name
    if fault or resolution_plan == []:
        assert not any(path.startswith("/archives/") for _, path in server.calls), name
    if conclusion == "failed":
        setup = complete["stepResults"][0]
        assert setup["action_name"] == "setup_job" and setup["conclusion"] == "failed", name


def root_archive(directories, *, standalone=False):
    """A valid tar stream that does not have exactly one top-level directory and nothing else."""
    output = BytesIO()
    with tarfile.open(fileobj=output, mode="w:gz") as bundle:
        for index in range(directories):
            member = tarfile.TarInfo(f"root-{index}")
            member.type = tarfile.DIRTYPE
            member.mode = 0o755
            bundle.addfile(member)
        if standalone:
            bundle.addfile(tarfile.TarInfo("file.txt"))
    return output.getvalue()


def main():
    listener = Path(sys.argv[1]).resolve(strict=True)
    node = listener.parent.parent / "externals/node24/bin/node"
    os.environ["NODE"] = str(node)
    first = archive(MANIFEST, {
        "one/action.yml": MANIFEST, "one/main.js": script("1"),
        "two/action.yml": MANIFEST, "two/main.js": script("2"),
    })
    second = archive(MANIFEST, {"main.js": script("b")})
    workflow = PinnedAction("acme/workflows", "8" * 40, "fixture")
    workflow_archive = archive(MANIFEST, {"main.js": script("w")})
    parent = PinnedAction("acme/composite", "3" * 40, "fixture")
    nested = PinnedAction("acme/other", "4" * 40, "fixture")
    composite_manifest = f"""name: nested resolution
description: synthetic composite fixture
runs:
  using: composite
  steps:
    - uses: $/inside
    - uses: acme//other\\\\deeper///multiple/action@{nested.commit}
"""
    parent_archive = archive(composite_manifest, {
        "inside/action.yml": MANIFEST,
        "inside/main.js": script("nested"),
    })
    nested_archive = archive(MANIFEST, {
        "deeper/multiple/action/action.yml": MANIFEST,
        "deeper/multiple/action/main.js": script("external"),
    })
    with Server(Resolver) as server:
        refs = [FIRST.reference("one"), SECOND.reference(), FIRST.reference("two")]
        group = [entry(i, ref) for i, ref in enumerate(refs)]
        for flag in ("true", "false"):
            check(listener, node, server, "group-" + flag, group, {FIRST: first, SECOND: second},
                  [operation(), operation(True), operation(True), operation(True)], variable=flag, executions="1b2")
            assert server.resolutions == [(FIRST.repository, FIRST.commit), (SECOND.repository, SECOND.commit)]
        local = [entry(0, {"type": 1, "repositoryType": "self", "path": "./missing"}, "false")]
        for variable, switch, batch in [("1", "", False), ("true", "", True), ("false", "$TrUe", True)]:
            check(listener, node, server, "self-only", local, {}, [] if batch else [operation()],
                  variable=variable, switch=switch)
        workflow_context = context_data({"workflow_repository": workflow.repository, "workflow_sha": workflow.commit})
        self_repository = [entry(0, {"type": 1, "repositoryType": "selfRepository", "path": ""})]
        check(listener, node, server, "self-repository-workflow-origin", self_repository,
              {workflow: workflow_archive}, [operation(), operation(True)], executions="w",
              extra_variables={"actions_self_repository": {"value": "true"}}, contexts=workflow_context,
              resolution_plan=[[(workflow.repository, workflow.commit, "")]])
        loopback = {"system.github.launch_endpoint": {"value": server.origin}}
        check(listener, node, server, "self-repository-disabled-fails-closed", self_repository, {}, [],
              conclusion="failed", extra_variables=loopback, contexts=workflow_context,
              resolution_plan=[])
        check(listener, node, server, "self-repository-missing-origin-fails-closed", self_repository, {}, [],
              conclusion="failed", extra_variables={**loopback, "actions_self_repository": {"value": "true"}},
              contexts=context_data({"workflow_repository": workflow.repository}),
              resolution_plan=[])
        # Collect every reference before contacting Launch. A valid earlier
        # entry must not cause a partial lookup for an invalid group.
        mixed = [entry(0, SECOND.reference()), entry(1, self_repository[0]["reference"])]
        check(listener, node, server, "self-repository-no-partial-group", mixed, {SECOND: second}, [],
              conclusion="failed", extra_variables={"actions_self_repository": {"value": "true"}},
              contexts=context_data({}), resolution_plan=[])

        composite_step = [entry(0, parent.reference())]
        # Legacy preparation resolves the parent again with the child path.
        # Batch preparation uses the cached parent. Both download it only once.
        for batch in ("false", "true"):
            children = [(nested.repository, nested.commit, "deeper/multiple/action")]
            if batch == "false":
                children.insert(0, (parent.repository, parent.commit, "inside"))
            check(listener, node, server, "composite-self-and-multi-segment-uses-" + batch, composite_step,
                  {parent: parent_archive, nested: nested_archive},
                  [operation(), operation(True), operation(), operation(True), operation(True)],
                  variable=batch, executions="nestedexternal",
                  extra_variables={"actions_self_repository": {"value": "true"}}, contexts=workflow_context,
                  resolution_plan=[[(parent.repository, parent.commit, "")], children])
        for fault, result in [
            ("missing", "succeeded"),
            ("no-list", "ArgumentNullException"),
            ("unresolvable", "UnresolvableActionDownloadInfoException"),
            ("rate-limit", "FailedToResolveActionDownloadInfoException"),
        ]:
            check(listener, node, server, fault, [group[1]], {SECOND: second}, [operation(result=result)],
                  fault=fault, conclusion="failed")
        check(listener, node, server, "malformed", [group[1]], {SECOND: second},
              [operation(result="FailedToResolveActionDownloadInfoException")],
              fault="malformed", conclusion="failed", retries=2)
        for deny, result in [(True, "AccessDeniedException"), (False, "InvalidActionArchiveException")]:
            check(listener, node, server, result, [group[1]], {SECOND: b"not a gzip archive"},
                  [operation(), operation(True, result)], deny=deny, conclusion="failed")
        for name, contents in [("empty", root_archive(0)), ("two-roots", root_archive(2)),
                               ("file-only", root_archive(0, standalone=True)),
                               ("extra-file", root_archive(1, standalone=True))]:
            check(listener, node, server, name, [group[1]], {SECOND: contents},
                  [operation(), operation(True, "InvalidOperationException")], conclusion="failed")
    print("Action preparation, workflow origins, scoped downloads and telemetry passed.")


if __name__ == "__main__":
    main()
