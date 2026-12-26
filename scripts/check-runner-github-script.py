#!/usr/bin/env python3
"""Exercise the real GitHub Script action against a two-page loopback REST service."""

import argparse
import json
from pathlib import Path
import secrets
import shutil
import tempfile
from urllib.parse import parse_qs, urlsplit

from runner_fixture import (
    LaunchFixture, PinnedAction, Server, checked_candidate, download_actions, expression, link_or_copy, mapping,
    run_fixture_job,
)


GITHUB_SCRIPT = PinnedAction(
    "actions/github-script", "3a2844b7e9c422d3c10d287c895573f7108da1b3",
    "611ebf1a5867431821428d2d70995902c6f7746336b4b397ecf5192f3d1d18c1", "9.0.0",
)
RUNS = "/api/v3/repos/acme/demo/actions/runs"


class RestFixture(LaunchFixture):
    def route(self):
        request = urlsplit(self.path)
        if not request.path.startswith("/api/"):
            return super().route()
        if self.command != "GET" or request.path != RUNS:
            raise AssertionError("unexpected REST operation")
        if self.headers.get("Authorization") != f"token {self.server.github_token}":
            raise AssertionError("the action did not use the GitHub job token")
        page = len(self.server.pages) + 1
        expected = {"per_page": ["1"]}
        if page == 2:
            expected["page"] = ["2"]
        if page > 2 or parse_qs(request.query, keep_blank_values=True) != expected:
            raise AssertionError("unexpected REST pagination")
        self.server.pages.append(page)
        result = {"total_count": 2, "workflow_runs": [{"id": 100 + page}]}
        body = json.dumps(result).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        if page == 1:
            self.send_header("Link", f'<{self.server.origin}{RUNS}?per_page=1&page=2>; rel="next"')
        self.end_headers()
        self.wfile.write(body)


def steps(origin):
    # Confirm the SDK destination before allowing any network operation.
    script = """
const endpoint = github.request.endpoint("GET /repos/{owner}/{repo}/actions/runs", context.repo)
if (endpoint.url !== process.env.EXPECTED_RUNS || context.apiUrl !== process.env.EXPECTED_API) {
  throw new Error("unexpected GitHub context or SDK destination")
}
const rows = await github.paginate(github.rest.actions.listWorkflowRunsForRepo, {
  ...context.repo, per_page: 1
})
core.setOutput("count", rows.length)
return {ids: rows.map(row => row.id)}
"""
    return [{
        "type": 4, "id": "00000000-0000-0000-0000-000000000001",
        "name": "query", "contextName": "query", "displayName": "Fetch two workflow runs",
        "condition": "success()", "reference": GITHUB_SCRIPT.reference(), "inputs": mapping(script=script),
        "environment": mapping(EXPECTED_API=origin + "/api/v3", EXPECTED_RUNS=origin + RUNS),
    }, {
        "type": 4, "id": "00000000-0000-0000-0000-000000000002",
        "name": "verify", "contextName": "verify", "displayName": "Consume the action outputs",
        "condition": "success()", "reference": {"type": 3},
        "inputs": mapping(shell="bash", script='test "$COUNT:$FIRST:$LAST" = "2:101:102"\n'),
        "environment": mapping(COUNT=expression("steps.query.outputs.count"),
                               FIRST=expression("fromJSON(steps.query.outputs.result).ids[0]"),
                               LAST=expression("fromJSON(steps.query.outputs.result).ids[1]")),
    }]


def run_listener(listener, archives, timeout):
    with tempfile.TemporaryDirectory(prefix="runner-script-") as temporary, Server(RestFixture) as server:
        root = Path(temporary) / "runner"
        shutil.copytree(listener.parent.parent, root, copy_function=link_or_copy)
        server.github_token = secrets.token_hex(24)
        server.pages = []
        server.reset(steps(server.origin), archives=archives,
                     variables={"system.github.token": {"value": server.github_token, "isSecret": True}},
                     jobOutputs=mapping(result=expression("steps.query.outputs.result"),
                                        count=expression("steps.query.outputs.count")))
        run_fixture_job(root, server, timeout, "github-script", github_url=server.origin + "/acme/demo")
        if server.complete["conclusion"] != "succeeded" or server.pages != [1, 2]:
            raise AssertionError(f"GitHub Script job did not complete both pages ({len(server.pages)} received)")
        outputs = {key: value["value"] for key, value in server.complete["outputs"].items()}
        if outputs.get("count") != "2" or json.loads(outputs["result"]) != {"ids": [101, 102]}:
            raise AssertionError("GitHub Script output mismatch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args()
    listener = checked_candidate(parser, args)
    with tempfile.TemporaryDirectory(prefix="runner-script-source-") as temporary:
        run_listener(listener, download_actions(temporary, GITHUB_SCRIPT), args.timeout)
    print(json.dumps({"case": "remote-actions-github-script", "passed": True}))


if __name__ == "__main__":
    main()
