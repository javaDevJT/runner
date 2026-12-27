"""Review the worker and plugin context accessor surface at the C# pin.

The inventory deliberately counts *mentions*. A reference in an
interpolated expression must survive the scan, including the nested
"job" lookup in the debugger. A new textual example, unrecognized
accessor, method group, escaped key or computed operand needs review
before updating the pin. This is not a general C# parser.
"""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path
import re

from telemetry import check_anchor
from upstream import require

HEADER = "source\toperation\trole\toperand\tpolicy\tobligation"
METHODS = {
    "GetGitHubContext", "GetRunnerContext", "GetExpressionValues",
    "SetGitHubContext", "SetRunnerContext", "SetEnvContext",
    "SetOutput", "SetStepConclusion", "WriteWebhookPayload",
}
# Neither the assembly load context nor selection of the debugger's
# execution object is a value dictionary access.
UNRELATED = {
    ("src/Runner.Common/HostContext.cs", 100, "GetLoadContext"),
    ("src/Runner.Worker/Dap/DapDebugger.cs", 1594, "GetCurrentExecutionContext"),
    ("src/Runner.Worker/Dap/DapDebugger.cs", 1865, "GetCurrentExecutionContext"),
    ("src/Runner.Worker/Dap/DapDebugger.cs", 1872, "GetCurrentExecutionContext"),
}
MENTION = re.compile(
    r"\b(?:(?:Get|Set)[A-Z]\w*Context|GetExpressionValues|SetOutput|SetStepConclusion|WriteWebhookPayload)\b"
)
DECLARATION = re.compile(
    r"\s*(?P<visibility>public\s+(?:static\s+)?|private\s+)?(?:String|string|void|DictionaryContextData)\s+"
)
ARGUMENT = re.compile(r'(?:"[\w-]+"|[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)')
CALL = re.compile(r"\s*\(\s*")
NO_ARGUMENT = "WriteWebhookPayload"
GETTERS = {"GetGitHubContext", "GetRunnerContext"}


@dataclass(frozen=True)
class Site:
    ref: str
    operation: str
    role: str
    operand: str


def inspect(path: str, lines: list[str]) -> list[Site]:
    body = "\n".join(lines)
    breaks = [m.start() for m in re.finditer("\n", body)]
    sites = []
    for hit in MENTION.finditer(body):
        op = hit[0]
        first = bisect_right(breaks, hit.start()) + 1
        if (path, first, op) in UNRELATED:
            continue
        label = f"{path}:{first}"
        require(op in METHODS, f"{label}: unknown context method {op}")
        opening = CALL.match(body, hit.end())
        if opening is None:
            raise ValueError(f"{label}: review context method reference {op}")
        start = body.rfind("\n", 0, hit.start()) + 1
        declaration = DECLARATION.fullmatch(body[start:hit.start()])
        operand = "-"
        role = "call"
        end = opening.end()
        if declaration:
            role = "definition" if declaration["visibility"] else "interface"
        elif op == NO_ARGUMENT:
            require(body.startswith(")", end), f"{label}: unexpected payload arguments")
        else:
            value = ARGUMENT.match(body, end)
            if value is None or not re.match(r"\s*[,)]", body[value.end():]):
                raise ValueError(f"{label}: review context operand for {op}")
            operand = value[0]
            require(op not in GETTERS or operand.startswith('"'), f"{label}: dynamic context key")
            end = value.end()
        last = bisect_right(breaks, end - 1) + 1
        sites.append(Site(f"{label}-{last}", op, role, operand))
    return sites


def detect(source: dict[str, list[str]]) -> list[Site]:
    return [site for path, lines in sorted(source.items())
            if path.startswith("src/Runner.") and path.endswith(".cs")
            for site in inspect(path, lines)]


def check(path: Path, definitions: dict, source: dict[str, list[str]] | None) -> tuple[int, int]:
    rows = path.read_text().splitlines()
    require(rows and rows[0] == HEADER, f"{path}: invalid context method header")
    sites = []
    contracts = {}
    for number, row in enumerate(rows[1:], 2):
        label = f"{path}:{number}"
        cells = row.split("\t")
        require(len(cells) == 6 and len(cells[5].strip()) >= 12, f"{label}: missing context classification")
        ref, op, role, operand, policy, _ = cells
        require(ref.startswith("src/Runner.") and ".cs:" in ref, f"{label}: invalid context source")
        require(op in METHODS and role in {"call", "interface", "definition"},
                f"{label}: invalid context method or role")
        if role == "call" and op != NO_ARGUMENT:
            require(ARGUMENT.fullmatch(operand), f"{label}: invalid context operand")
            require(op not in GETTERS or operand.startswith('"'), f"{label}: dynamic context key")
        else:
            require(operand == "-", f"{label}: unexpected context operand")
        check_anchor(label, ref, policy, path.parent, definitions, contracts, source, "context method")
        sites.append(Site(ref, op, role, operand))
    require(sites and len(sites) == len(set(sites)), f"{path}: missing or duplicate context method")
    if source is not None:
        require(sites == detect(source), f"{path}: context inventory differs from pinned source")
    return len(sites), sum(s.role == "call" for s in sites)
