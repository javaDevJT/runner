"""Keep authorization ahead of checkout and private runner allocation."""

import ast
from pathlib import Path
import re
import unittest


WORKFLOWS = Path(__file__).resolve().parents[1] / ".github/workflows"
OWNER = 123842956
REPO = 1505061180
SHA = "a" * 40


def workflow(name):
    return (WORKFLOWS / f"{name}.yml").read_text()


def admission(name):
    # Only the first job defines the common predicate. Actionlint checks YAML.
    match = re.search(r"^    if: (?:&trusted )?>-\n((?:      .+\n)+)", workflow(name), re.M)
    return " ".join(match[1].split())


def evaluate(node, values):
    # Deliberately limited to the gate's boolean operators and typed equalities.
    # Refuse new expressions until their authority implications are reviewed.
    if isinstance(node, ast.BoolOp):
        combine = {ast.And: all, ast.Or: any}[type(node.op)]
        return combine(evaluate(child, values) for child in node.values)
    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        left = values[ast.unparse(node.left)]
        right = node.comparators[0]
        if isinstance(right, ast.Constant):
            target = right.value
        elif ast.unparse(right) == "format('ci:{0}', github.event.pull_request.head.sha)":
            target = "ci:" + values["github.event.pull_request.head.sha"]
        else:
            target = values[ast.unparse(right)]
        return {ast.Eq: left == target, ast.NotEq: left != target}[type(node.ops[0])]
    raise ValueError(f"Unexpected authorization expression: {ast.dump(node)}")


class PullRequestAccessTests(unittest.TestCase):
    def allowed(self, *, author=OWNER, actor=OWNER, trigger="javaDevJT", action="opened",
                label=None, head=REPO, sha=SHA, event="pull_request", attempt=1, repository=REPO):
        condition = admission("build").replace("&&", "and").replace("||", "or")
        return evaluate(ast.parse(condition, mode="eval").body, {
            "github.repository": "javaDevJT/runner",
            "github.repository_id": str(repository),
            "github.event.repository.id": repository,
            "github.actor_id": str(actor),
            "github.triggering_actor": trigger,
            "github.run_attempt": str(attempt),
            "github.event_name": event,
            "github.event.action": action,
            "github.event.label.name": label,
            "github.event.pull_request.head.repo.id": head,
            "github.event.pull_request.head.sha": sha,
            "github.event.pull_request.user.id": author,
        })

    def test_private_entry_points_share_the_gate(self):
        for name in ("renovate-ci", "codeql"):
            self.assertEqual(admission(name), admission("build"))
        for name in ("build", "renovate-ci"):
            source = workflow(name)
            self.assertIn("types: [opened, synchronize, reopened, labeled]", source)
            self.assertIn("ref: ${{ github.event.pull_request.head.sha }}", source)
        pr_workflows = set()
        for path in WORKFLOWS.glob("*.y*ml"):
            source = path.read_text()
            self.assertNotRegex(source, r"(?m)^  pull_request_target:")
            if re.search(r"(?m)^  pull_request:", source):
                pr_workflows.add(path.stem)
        self.assertEqual(pr_workflows, {"build", "renovate-ci"})
        jobs = workflow("build").split("\njobs:\n")[1]
        for name in ("semgrep", "codeql", "hash-files", "linux", "mutations", "workflows", "image"):
            job = jobs.split(f"\n  {name}:\n")[1]
            self.assertIn("    if: *trusted\n", job.split("\n\n")[0], name)

    def test_manual_and_indirect_entry_points(self):
        owner = "github.actor_id == '123842956' && github.triggering_actor == 'javaDevJT'"
        for name in ("node-upgrade", "quarterback-build-receipt", "release"):
            self.assertIn(owner, admission(name))
        self.assertIn(owner, workflow("build").split("\n  release:\n", 1)[1])
        for name in ("artifact-cleanup", "quarterback-build-receipt"):
            gate = admission(name)
            self.assertNotIn("pull_request", gate)
            self.assertIn("github.event.workflow_run.event == 'workflow_dispatch'", gate)
            self.assertIn("github.event.workflow_run.actor.id == 123842956", gate)
            self.assertIn("github.event.workflow_run.triggering_actor.id == 123842956", gate)

    def test_automatic_requires_both_owner_identities_and_a_local_head(self):
        for action in ("opened", "synchronize", "reopened"):
            self.assertTrue(self.allowed(action=action))
            self.assertFalse(self.allowed(action=action, head=17))
            self.assertFalse(self.allowed(action=action, actor=17))
            for other in (17, 29139614, 341165314, 49699333):
                self.assertFalse(self.allowed(action=action, author=other, actor=other, trigger="other"))
                self.assertFalse(self.allowed(action=action, author=other))
        self.assertFalse(self.allowed(repository=17, head=17))

    def test_owner_label_grants_only_the_current_local_head(self):
        request = dict(author=17, action="labeled", label=f"ci:{SHA}")
        self.assertTrue(self.allowed(**request))
        self.assertFalse(self.allowed(**request, sha="b" * 40))
        self.assertFalse(self.allowed(action="labeled", label="ci:run"))
        self.assertFalse(self.allowed(action="labeled", label="ci:", sha=""))
        self.assertFalse(self.allowed(**request, head=17))
        self.assertFalse(self.allowed(**request, actor=17))
        self.assertFalse(self.allowed(**request, trigger="other", attempt=2))
        self.assertFalse(self.allowed(action="labeled", label="documentation"))
        self.assertFalse(self.allowed(author=17, action="synchronize", label=f"ci:{SHA}"))

    def test_dispatch_retry_and_background_events(self):
        for event in ("workflow_dispatch", "pull_request"):
            self.assertFalse(self.allowed(event=event, actor=17, attempt=2))
            self.assertFalse(self.allowed(event=event, trigger="other", attempt=2))
            self.assertTrue(self.allowed(event=event, attempt=2))
        for event in ("schedule", "push"):
            self.assertTrue(self.allowed(event=event, actor=17, trigger="other"))
            self.assertFalse(self.allowed(event=event, actor=17, trigger="other", attempt=2))
        self.assertFalse(self.allowed(event="issue_comment"))
