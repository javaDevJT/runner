"""Connect worker queue call sites to reviewed source ranges on proof functions.

The patterns describe the C# queue API at this revision. They are a second
review gate on top of the source hashes, not a general C# parser. A new
consumer of either optional context method requires an explicit review.
"""

from __future__ import annotations

from dataclasses import dataclass
from bisect import bisect_right
from pathlib import Path
import re

from telemetry import check_anchor
from upstream import require

HEADER = "source\tlane\trole\toperation\tpolicy\tobligation"
QUEUE = "src/Runner.Common/JobServerQueue.cs"

# Calls to these methods are interesting regardless of receiver spelling.
# The two optional timeline writers have declarations but no caller here.
OPTIONAL = {"Progress", "UpdateDetailTimelineRecord"}
PUBLIC = {
    "QueueWebConsoleLine": "console",
    "QueueFileUpload": "actions",
    "QueueResultsUpload": "results",
    "QueueTimelineRecordUpdate": "timeline",
    "QueueAttachFile": "actions",
    "QueueSummaryFile": "results",
    "QueueDiagnosticLogFile": "results",
    "Progress": "timeline",
    "UpdateDetailTimelineRecord": "timeline",
    "ShutdownQueue": "lifecycle",
    "ReportThrottling": "lifecycle",
    "JobServerQueueThrottling_EventReceived": "lifecycle",
}
CONSUMERS = {
    "ProcessWebConsoleLinesQueueAsync": "console",
    "ProcessFilesUploadQueueAsync": "actions",
    "ProcessResultsUploadQueueAsync": "results",
    "ProcessTimelinesUpdateQueueAsync": "timeline",
}
LOCAL = {
    "throttlingEvent": "lifecycle",
    "SendResultsTelemetry": "timeline",
    "MergeTimelineRecords": "timeline",
    "UploadFile": "actions",
    "UploadSummaryFile": "results",
    "UploadResultsDiagnosticLogsFile": "results",
    "UploadResultsStepLogFile": "results",
    "UploadResultsJobLogFile": "results",
    "UploadResultsFile": "results",
    "uploadHandler": "results",
}
STORAGE = {
    "_webConsoleLineQueue": "console",
    "_fileUploadQueue": "actions",
    "_resultsFileUploadQueue": "results",
    "_timelineUpdateQueue": "timeline",
    "recordQueue": "timeline",
    "_bufferedRetryRecords": "timeline",
    "_allTimelines": "timeline",
}
STORAGE_ROLE = {
    "Enqueue": "put", "TryDequeue": "take", "TryAdd": "install",
    "TryGetValue": "lookup", "ContainsKey": "lookup", "Remove": "retire",
    "Add": "install", "Contains": "lookup", "Any": "check",
}
SERVICES = {
    "_jobServer.InitializeWebsocketClient": "lifecycle",
    "_resultsServer.InitializeResultsClient": "lifecycle",
    "_jobServer.DisposeAsync": "lifecycle",
    "_resultsServer.DisposeAsync": "lifecycle",
    "_resultsServer.AppendLiveConsoleFeedAsync": "console",
    "_jobServer.AppendTimelineRecordFeedAsync": "console",
    "_jobServer.CreateTimelineAsync": "timeline",
    "_jobServer.UpdateTimelineRecordsAsync": "timeline",
    "_resultsServer.UpdateResultsWorkflowStepsAsync": "timeline",
    "_jobServer.CreateLogAsync": "actions",
    "_jobServer.AppendLogContentAsync": "actions",
    "_jobServer.CreateAttachmentAsync": "actions",
    "_resultsServer.CreateResultsStepSummaryAsync": "results",
    "_resultsServer.CreateResultsDiagnosticLogsAsync": "results",
    "_resultsServer.CreateResultsStepLogAsync": "results",
    "_resultsServer.CreateResultsJobLogAsync": "results",
}
QUEUE_FUNCTIONS = {"Start", "ShutdownAsync"}
WORKER = re.compile(r"\b(?:Queue[A-Z]\w*|Progress|UpdateDetailTimelineRecord|ShutdownQueue|"
                    r"ReportThrottling|JobServerQueueThrottling_EventReceived)\s*\(")
RUNNER = re.compile(r"\b_?jobServerQueue\s*\??\.\s*(?P<name>\w+)\s*\(")
INTERNAL = re.compile(
    r"\b(?:(?P<receiver>_jobServer|_resultsServer|_webConsoleLineQueue|_fileUploadQueue|"
    r"_resultsFileUploadQueue|_timelineUpdateQueue|recordQueue|_bufferedRetryRecords|_allTimelines)\s*(?:\[[^;\]]+\]\s*)?\??\.\s*"
    r"(?P<method>\w+)|(?P<local>Process\w+QueueAsync|Start|ShutdownAsync|throttlingEvent|"
    r"SendResultsTelemetry|MergeTimelineRecords|Upload\w*File|uploadHandler))\s*\("
)
DECL = re.compile(r"\b(?:void|List<TimelineRecord>|Task(?:<[^;{}()]+>)?)\s*$")
SPECIAL = {
    "JobRecordUpdated.Task": ("lifecycle", "wait"),
    "_jobRecordUpdated.Task.IsCompleted": ("lifecycle", "check"),
    "_jobRecordUpdated.TrySetResult": ("lifecycle", "signal"),
    "_jobCompletionSource.TrySetResult": ("lifecycle", "signal"),
    "Task.WhenAll(_allDequeueTasks)": ("lifecycle", "join"),
    "_bufferedRetryRecords[update.TimelineId]": ("timeline", "put"),
    "_timelineUpdateQueue[_jobTimelineId]": ("timeline", "install"),
    "_jobServerQueue.JobTelemetries": ("lifecycle", "collect"),
    "_jobServerQueue.JobServerQueueThrottling": ("lifecycle", "subscribe"),
}
SPECIAL_PATTERN = re.compile(r"\b(?:" + "|".join(re.escape(s) for s in SPECIAL) + r")")


@dataclass(frozen=True)
class Site:
    source: str
    lane: str
    role: str
    operation: str


def describe(op: str, role: str) -> str:
    """Validate each role even when no C# tree is available."""
    if op in PUBLIC or op in LOCAL:
        roles = {"implementation"}
        if op in PUBLIC:
            roles.add("interface")
        if op not in OPTIONAL:
            roles.add("call")
        require(role in roles, f"review worker use of {op} ({role})")
        return PUBLIC[op] if op in PUBLIC else LOCAL[op]
    if op in QUEUE_FUNCTIONS:
        require(role in {"interface", "implementation", "call"}, f"review lifecycle call {op}")
        return "lifecycle"
    if op in CONSUMERS:
        require(role in {"implementation", "invoke", "drain"}, f"review consumer {op}")
        return CONSUMERS[op]
    if op in SERVICES:
        require(role == "client", f"review service call {op}")
        return SERVICES[op]
    if op in SPECIAL:
        lane, expected = SPECIAL[op]
        require(role == expected, f"review queue notification {op}")
        return lane
    receiver, _, method = op.partition(".")
    if receiver in STORAGE:
        require(STORAGE_ROLE.get(method) == role, f"review queue storage {op}")
        return STORAGE[receiver]
    raise ValueError(f"unclassified worker queue operation {op}")


# Keep character positions stable for exact source locations. A queue name
# inside a trace message or a commented-out sample is not an active use.
NON_CODE = re.compile(
    r'//[^\n]*|/\*[\s\S]*?\*/|@"(?:""|[^"])*"|"(?:\\.|[^"\\\n])*"|'
    r"'(?:\\.|[^'\\\n])*'"
)
VISIBILITY = re.compile(r"\b(?:public|private|internal|protected)\b")
CALL_MODE = re.compile(r"\s*runOnce\s*:\s*true\s*\)")

# A new method group can introduce a second caller with no Method(...)
# spelling at the dispatch site. Review bare references separately from
# direct calls, including the one subscription permitted at this pin.
PUBLIC_REFERENCE = re.compile(r"\b(?:" + "|".join(PUBLIC) + r")\b(?!\s*\()")
QUEUE_REFERENCE = re.compile(
    r"\b(?:_jobServer|_resultsServer)\s*\??\.\s*\w+\b(?!\s*\()|"
    r"\b(?:" + "|".join([*CONSUMERS, *(op for op in LOCAL if op not in {
        "throttlingEvent", "uploadHandler"})]) + r")\b(?!\s*\()"
)
SUBSCRIPTION = "_jobServerQueue.JobServerQueueThrottling += JobServerQueueThrottling_EventReceived;"


def worker_sites(path: str, lines: list[str]) -> list[Site]:
    raw = "\n".join(lines)
    if path != QUEUE and not any(token in raw for token in (
            "Queue", "Progress", "UpdateDetailTimelineRecord", "ReportThrottling")):
        return []
    text = NON_CODE.sub(lambda m: " " * len(m[0]), raw)
    for hit in PUBLIC_REFERENCE.finditer(text):
        line = text[text.rfind("\n", 0, hit.start()) + 1:].partition("\n")[0].strip()
        require(line == SUBSCRIPTION, f"{path}: review queue method reference {hit[0]}")
    if path == QUEUE:
        group = QUEUE_REFERENCE.search(text)
        if group:
            raise ValueError(f"{path}: review queue method reference {group[0]}")
    breaks = [m.start() for m in re.finditer("\n", raw)]
    hits = []

    def add(match, op, role):
        first = bisect_right(breaks, match.start()) + 1
        last = bisect_right(breaks, match.end() - 1) + 1
        ref = f"{path}:{first}-{last}"
        hits.append((match.start(), Site(ref, describe(op, role), role, op)))

    def declaration(match):
        start = max(text.rfind(c, 0, match.start()) for c in ";{}")
        prefix = text[start + 1:match.start()]
        if DECL.search(prefix):
            return "implementation" if VISIBILITY.search(prefix) else "interface"
        return None

    for hit in WORKER.finditer(text):
        name = hit[0][:-1].strip()
        add(hit, name, declaration(hit) or "call")
    for hit in RUNNER.finditer(text):
        name = hit["name"]
        if name in PUBLIC:
            continue  # The method name was already counted by WORKER.
        require(name in QUEUE_FUNCTIONS, f"{path}: review queue call {name}")
        add(hit, name, "call")
    if path == QUEUE:
        for hit in INTERNAL.finditer(text):
            op = hit["local"]
            if op:
                role = declaration(hit)
                if role:
                    add(hit, op, role)
                elif op in LOCAL:
                    add(hit, op, "call")
                elif op not in QUEUE_FUNCTIONS:
                    if CALL_MODE.match(text, hit.end()):
                        role = "drain"
                    else:
                        require(re.match(r"\s*\)", text[hit.end():]), f"{path}: review {op} arguments")
                        role = "invoke"
                    add(hit, op, role)
            else:
                field, method = hit["receiver"], hit["method"]
                role = "client"
                if field in STORAGE:
                    role = STORAGE_ROLE.get(method, "unknown")
                add(hit, f"{field}.{method}", role)
    for hit in SPECIAL_PATTERN.finditer(text):
        add(hit, hit[0], SPECIAL[hit[0]][1])
    return [site for _, site in sorted(hits, key=lambda row: row[0])]


def detect(source: dict[str, list[str]]) -> list[Site]:
    return [item for path, lines in sorted(source.items())
            if path.endswith(".cs") and path.startswith("src/Runner.")
            for item in worker_sites(path, lines)]


def check(path: Path, definitions: dict, source: dict[str, list[str]] | None) -> tuple[int, int]:
    rows = path.read_text().splitlines()
    require(rows and rows[0] == HEADER, f"{path}: invalid worker queue header")
    sites = []
    contracts = {}
    for number, row in enumerate(rows[1:], 2):
        label = f"{path}:{number}"
        cells = row.split("\t")
        require(len(cells) == 6 and len(cells[5].strip()) >= 12, f"{label}: missing queue classification")
        ref, lane, role, operation, policy, _ = cells
        require(lane == describe(operation, role), f"{label}: wrong queue lane for {operation}")
        check_anchor(label, ref, policy, path.parent, definitions, contracts, source, "queue")
        sites.append(Site(ref, lane, role, operation))
    require(sites and len(set(sites)) == len(sites), f"{path}: missing or duplicate queue site")
    if source is not None:
        require(sites == detect(source), f"{path}: worker queue inventory differs from pinned source")
    return len(sites), sum(s.role == "client" for s in sites)
