"""Check which DTO members the pinned listener and queue actually change.

The declaration inventory determines the set of fields. This scanner accepts
the assignment forms in the pinned methods and rejects unfamiliar writes.
The whole-source digest covers the rest of the program and the method syntax.
"""

from __future__ import annotations

from pathlib import Path
import json
import re

from schema import Member
from upstream import require

CONFIG = "src/Runner.Listener/Configuration/ConfigurationManager.cs"
QUEUE = "src/Runner.Common/JobServerQueue.cs"
DISPATCH = "src/Runner.Listener/JobDispatcher.cs"
RECORD = "src/Sdk/DTWebApi/WebApi/TimelineRecord.cs"
WORKFLOW = "src/Sdk/DTPipelines/workflow-v1.0.json"
EXTENSION = re.compile(r"\b(?:JsonExtensionData(?:Attribute)?|IExtensibleDataObject)\b")
ALIASES = {"Id": "Identifier", "OSDescription": "OperatingSystem", "ProvisioningState": "Provisioning",
           "MaxParallelism": "Parallelism", "CreatedOn": "Created", "StatusChangedOn": "StatusChanged",
           "AssignedRequest": "Assigned", "LastCompletedRequest": "Completed"}
SETTERS = {"new TaskAgentAuthorization": "NewKey", "BuildConstants.RunnerPackage.Version": "CurrentVersion",
           "RuntimeInformation.OSDescription": "CurrentSystem", "ephemeral": "RequestedLifetime",
           "disableUpdate": "RequestedUpdate", "1": "OneJob"}
EDITS = {"ErrorCount++;": "Increment", "Issues.Add(issue);": "Append",
         "Result = TaskResult.Failed;": "Fail", "State = TimelineRecordState.Completed;": "Complete"}


def method(lines: list[str], signature: str) -> list[str]:
    starts = [n for n, line in enumerate(lines) if line.lstrip().startswith(signature)]
    require(len(starts) == 1, f"expected exactly one {signature}")
    start = starts[0]
    close = lines[start].split("private", 1)[0] + "}"
    end = next((n for n in range(start + 1, len(lines)) if lines[n] == close), None)
    require(end is not None, f"missing end of {signature}")
    return [line.strip() for line in lines[start + 1:end] if line.strip() and not line.lstrip().startswith("//")]


def columns(members: list[Member], owners: set[str]) -> set[str]:
    keys = []
    for entry in members:
        if entry.owner in owners:
            # Private backing fields such as m_links have PascalCase accessors.
            name = entry.member
            keys.append(name[2].upper() + name[3:] if name.startswith("m_") else name)
    require(keys and len(keys) == len(set(keys)), f"ambiguous members in {sorted(owners)}")
    return set(keys)


def agent_writes(body: list[str]) -> dict[str, str]:
    writes = {}
    for line in body:
        if not line.startswith("agent.") or line.startswith("agent.Labels.Add("):
            continue
        if line == "agent.Labels.Clear();":
            key, origin = "Labels", "Rebuilt"
        else:
            match = re.fullmatch(r"agent\.(\w+) = ([^;]+);?", line)
            require(match and match[2] in SETTERS, f"unrecognized replacement assignment: {line}")
            key, origin = match[1], SETTERS[match[2]]
        require(key not in writes, f"duplicate replacement assignment: {key}")
        writes[key] = origin
    return writes


def clone_members(body: list[str]) -> set[str]:
    names = set()
    for line in body:
        if match := re.fullmatch(r"this\.(\w+) = recordToBeCloned\.(\w+);", line):
            require(match[1] == match[2], f"timeline clone cross-wired: {line}")
            names.add(match[1])
    special = {
        "Log": "this.Log = new TaskLogReference",
        "Details": "this.Details = new TimelineReference",
        "Issues": "this.Issues.AddRange(recordToBeCloned.Issues.Select(i => i.Clone()));",
        "PreviousAttempts": "this.m_previousAttempts.AddRange(recordToBeCloned.m_previousAttempts);",
        "Variables": "m_variables[kvp.Key] = kvp.Value.Clone();",
    }
    return names | {name for name, statement in special.items() if statement in body}


def merge_rules(body: list[str], names: set[str]) -> dict[str, str]:
    rules = dict.fromkeys(names, "First")
    require("dict.Add(rec.Id, rec);" in body, "unexpected initial timeline record")
    for i, line in enumerate(body):
        if not line.startswith("timelineRecord."):
            continue
        if line == "timelineRecord.Issues.Clear();":
            require(body[max(0, i - 2):i] == ["if (rec.Issues.Count > 0)", "{"],
                    "missing nonempty timeline issue guard")
            continue
        if line == "timelineRecord.Issues.AddRange(rec.Issues.Select(i => i.Clone()));":
            require(i and body[i - 1] == "timelineRecord.Issues.Clear();", "timeline issue list not replaced")
            key, rule = "Issues", "Nonempty"
        elif line == "timelineRecord.Variables[variable.Key] = variable.Value.Clone();":
            require(body[max(0, i - 2):i] == ["foreach (var variable in rec.Variables)", "{"],
                    "unexpected timeline variable source")
            key, rule = "Variables", "Overlay"
        else:
            assignment = re.fullmatch(r"timelineRecord\.(\w+) = rec\.\1( \?\? timelineRecord\.\1)?;", line)
            require(assignment, f"unrecognized timeline assignment: {line}")
            key = assignment[1]
            if assignment[2]:
                rule = "Defined"
            else:
                condition = f"rec.{key}" if key == "IsBackground" else f"rec.{key} > 0"
                require(body[max(0, i - 2):i] == [f"if ({condition})", "{"],
                        f"unexpected timeline guard for {key}")
                rule = "Sticky" if key == "IsBackground" else "Positive"
        require(rules.get(key) == "First", f"unknown or repeated timeline assignment: {line}")
        rules[key] = rule
    return rules


def crash_edits(body: list[str]) -> dict[str, str]:
    edits = {}
    for line in body:
        if line.startswith("jobRecord."):
            action = line.removeprefix("jobRecord.")
            require(action in EDITS, f"unrecognized worker crash assignment: {action}")
            key = re.match(r"\w+", action)[0]
            require(key not in edits, f"repeated worker crash assignment: {key}")
            edits[key] = EDITS[action]
    return edits


def output_schema(workflow: dict) -> None:
    definitions = workflow.get("definitions", {})
    outputs = definitions.get("job-outputs", {})
    require(outputs == {"context": ["matrix"], "mapping": {
        "loose-key-type": "non-empty-string", "loose-value-type": "string-runner-context"}},
        "job output map or context changed")
    require(definitions.get("non-empty-string") == {"string": {"require-non-empty": True}},
            "job output key constraints changed")
    require(definitions.get("string-runner-context", {}).get("string") == {},
            "job output value constraints changed")


def check(root: Path, members: list[Member], source: dict[str, list[str]] | None) -> tuple[int, int]:
    agents = columns(members, {"TaskAgent", "TaskAgentReference"})
    names = columns(members, {"TimelineRecord"})
    agent = (root / "agent_body/specs/Lib.antt").read_text()
    modes = (root / "record_modes/specs/Lib.antt").read_text()
    crash = (root / "crash_patch/specs/Lib.antt").read_text()
    origins = dict(re.findall(r"^origin (\w+) (?:_|replace) = (.+)$", agent, re.M))
    rules = dict(re.findall(r"^rule (\w+) = (\w+)$", modes, re.M))
    fields = dict(re.findall(r"^field (\w+) = Record(\w+)$", modes, re.M))
    edits = dict(re.findall(r"^effect (\w+) = (\w+)$", crash, re.M))
    require({ALIASES.get(k, k) for k in agents} == origins.keys(), "agent origin coverage changed")
    require(rules.keys() == names and fields == {k: k for k in names}, "timeline field coverage changed")
    require(edits.pop("_", None) == "Preserve" and edits.keys() <= names, "invalid crash edit coverage")
    if source is not None:
        for path, lines in source.items():
            if path.endswith(".cs"):
                require(not EXTENSION.search("\n".join(lines)), f"unreviewed JSON extension data in {path}")
        output_schema(json.loads("\n".join(source[WORKFLOW])))
        observed = agent_writes(method(source[CONFIG], "private TaskAgent UpdateExistingAgent("))
        replacement = {ALIASES.get(k, k): value for k, value in observed.items()}
        require(replacement == {key: value for key, value in origins.items()
                                if not value.startswith("cond replace Existing ")},
                "replacement agent sources disagree with the protocol")
        cloned = clone_members(method(source[RECORD], "private TimelineRecord(TimelineRecord "))
        require(names == cloned, f"timeline clone coverage changed: {sorted(names ^ cloned)}")
        merged = merge_rules(method(source[QUEUE], "private List<TimelineRecord> MergeTimelineRecords("), names)
        require(merged == rules, "timeline merge choices disagree with the protocol")
        direct = crash_edits(method(source[DISPATCH], "private async Task LogWorkerProcessUnhandledException("))
        require(direct == edits, "listener crash edits disagree with the protocol")
    return len(agents), len(names)
