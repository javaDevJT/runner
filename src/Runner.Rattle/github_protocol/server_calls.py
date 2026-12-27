"""Check the runner's own server interfaces and the calls at the C# pin.

This scanner knows the naming and overloads used here. It reviews
text in Runner.* including interpolations. A new receiver, method
group, overload or declaration shape requires review. It is neither
a C# type checker nor a reachability analysis of the SDK.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path
import re
from typing import NamedTuple

from telemetry import check_anchor
from upstream import require

HEADER = "source\tinterface\tmember\trole\torigin\tpolicy\tobligation"
RECEIVERS = {
    "_runnerServer": "IRunnerServer", "runnerServer": "IRunnerServer",
    "_dotcomServer": "IRunnerDotcomServer",
    "_brokerServer": "IBrokerServer", "brokerServer": "IBrokerServer",
    "_jobServer": "IJobServer", "jobServer": "IJobServer", "js": "IJobServer",
    "_resultsServer": "IResultsServer",
    "runServer": "IRunServer", "rs": "IRunServer",
    "actionsRunServer": "IActionsRunServer", "launchServer": "ILaunchServer",
}
# Shared spellings on other receivers. These are SDK calls, transport
# operations and listener entry points, not calls to runner wrappers.
OTHER = {
    "_taskClient", "_genericTaskAgentClient", "_brokerHttpClient", "_runServiceHttpClient",
    "_requestTaskAgentClient", "_messageTaskAgentClient", "_actionsRunServerClient",
    "_locationClient", "_listener", "_connection", "connection", "_websocketClient",
    "_tunnelRelayHost", "dapClient",
}
INTERFACE = re.compile(r"\binterface\s+(I\w*(?:Server|Client)(?:V\d+)?)\b")
SIGNATURE = (
    r"(?P<result>Task(?:<[^;\n]*>)?|ValueTask|void|bool)\s+"
    r"(?P<member>\w+(?:<\w+>)?)\s*\((?P<args>(?:[^();]|default\(\w+\))*)\)"
)
DECLARATION = re.compile(SIGNATURE + r"(?:\s*where T : JobEvent)?\s*;")
PUBLIC = re.compile(r"\bpublic\s+(?:async\s+)?" + SIGNATURE)
OVERLOADS = {"GetAgentsAsync", "DeleteAgentAsync"}
DISPOSE = "DisposeAsync"


class Site(NamedTuple):
    ref: str
    owner: str
    member: str
    role: str
    origin: str

    def key(self) -> tuple[str, str]:
        return self.owner, self.member


def ref(path: str, body: str, position: int) -> str:
    line = body.count("\n", 0, position) + 1
    return f"{path}:{line}-{line}"


def signature(match: re.Match) -> tuple[str, str]:
    """Ignore parameter names and defaults. Keep order, types, result and generic parameter."""
    args = re.sub(r"\s+\w+\s*(?:=\s*[^,]+)?(?=,|$)", "", match["args"].strip())
    types = re.sub(r"\s+", "", re.sub(r"\bString\b", "string", args))
    return match["result"], types


def member(name: str, args: str) -> str:
    if name not in OVERLOADS:
        return name
    parts = args.split(",")
    require(len(parts) in {1, 2} and all(p.strip() for p in parts), f"{name}: unknown overload")
    return f"{name}/{len(parts)}"


def methods(path: str, body: str, match: re.Match) -> tuple[dict[str, tuple[str, str]], list[Site]]:
    owner = match[1]
    label = ref(path, body, match.start(1))
    clause = re.match(r"\s*:\s*IRunnerService(,\s*IAsyncDisposable)?\s*\{([^{}]*)\}", body[match.end():])
    require(clause, f"{label}: unsupported server interface")
    # Preserve offsets in a block with line comments.
    block = re.sub(r"//[^\n]*", lambda m: " " * len(m[0]), clause[2])
    require(not DECLARATION.sub("", block).strip(), f"{label}: unrecognized server declaration")
    declared = {}
    for row in DECLARATION.finditer(block):
        name = member(row["member"], row["args"])
        where = ref(path, body, match.end() + clause.start(2) + row.start("member"))
        require(name not in declared, f"{where}: duplicate server member {name}")
        declared[name] = (where, signature(row))
    if clause[1]:
        require(DISPOSE not in declared, f"{label}: duplicate inherited disposal")
        declared[DISPOSE] = (label, ("ValueTask", ""))
    locator = re.search(r"\[ServiceLocator\(Default\s*=\s*typeof\((\w+)\)\)\]\s*public\s+$",
                        body[:match.start()])
    require(locator, f"{label}: missing server service locator")
    implementation = re.search(r"\bclass\s+" + locator[1] +
                               r"\s*:\s*RunnerService,\s*" + owner + r"\s*\{", body)
    require(implementation and declared, f"{label}: missing server implementation or declarations")
    public = {}
    for row in PUBLIC.finditer(body, implementation.end()):
        name = member(row["member"], row["args"])
        if name in declared:
            require(name not in public and signature(row) == declared[name][1],
                    f"{label}: changed implementation signature for {name}")
            public[name] = row
    require(public.keys() == declared.keys(), f"{label}: missing server implementation")
    positions = {m.start("member") for m in public.values()}
    forwards = []
    # These are all the unqualified calls within the implementing service.
    names = "|".join(sorted({n.split("/")[0].split("<")[0] for n in declared}))
    for call in re.compile(r"(?<![\w.])(" + names + r")\b").finditer(body, implementation.end()):
        if call.start() in positions:
            continue
        tail = body[call.end():]
        if call[1] == "InitializeWebsocketClient" and re.match(r"\((TimeSpan delay|TimeSpan\.Zero|delay)\)", tail):
            continue  # private overload accepting a delay, not a ServiceEndpoint
        where = ref(path, body, call.start())
        require(re.match(r"\s*\(", tail), f"{where}: unrecognized internal server reference")
        if call[1] in OVERLOADS:
            require(re.match(r"\s*\(0,\s*\w+\)", tail), f"{where}: expected pool-zero delegation")
        name = call[1] + ("/2" if call[1] in OVERLOADS else "")
        forwards.append(Site(where, owner, name, "forward", "this"))
    return {n: (ref(path, body, m.start("member")), declared[n][0]) for n, m in public.items()}, forwards


def detect(source: dict[str, list[str]]) -> list[Site]:
    texts = {p: "\n".join(lines) for p, lines in source.items()
             if p.startswith("src/Runner.") and p.endswith(".cs")}
    services = {}
    sites = []
    for path, body in texts.items():
        for match in INTERFACE.finditer(body):
            require(match[1] not in services, f"{path}: duplicate server interface")
            services[match[1]], forwarded = methods(path, body, match)
            sites.extend(forwarded)
    require(services, "no server interfaces found")
    # Unknown receivers of shared member names deserve a review, even
    # when C# infers the type with var. DisposeAsync is ubiquitous on
    # unrelated types, so count it only on identified server receivers.
    names = {n.split("/")[0].split("<")[0] for members in services.values() for n in members}
    names.discard(DISPOSE)
    declared_type = re.compile(r"\b(" + "|".join(sorted(services)) + r")\s+(\w+)\b")
    access = re.compile(
        r"(?:(?P<receiver>\b\w+)\s*\??)?\.\s*(?P<name>" + "|".join(sorted(names)) + r")\b"
        r"|\b(?P<server>" + "|".join(RECEIVERS) + r")\s*\??\s*\.\s*(?P<other>\w+)\b"
    )
    lookup = re.compile(r"\b(GetService|CreateService)\s*<\s*(" + "|".join(sorted(services)) + r")\s*>")
    for path, body in texts.items():
        for get in lookup.finditer(body):
            where = ref(path, body, get.start())
            host = re.search(r"\b([Hh]ostContext)\s*\.\s*$", body[:get.start()])
            require(host and re.match(r"\s*\(\s*\)", body[get.end():]),
                    f"{where}: unknown server factory call")
            sites.append(Site(where, get[2], get[1], "factory", host[1]))
        for typed in declared_type.finditer(body):
            require(RECEIVERS.get(typed[2]) == typed[1], f"{path}: unreviewed server receiver {typed[2]}")
        for call in access.finditer(body):
            receiver = call["receiver"] or call["server"]
            if receiver in OTHER:
                continue
            op = call["name"] or call["other"]
            where = ref(path, body, call.start("name" if call["name"] else "other"))
            owner = RECEIVERS.get(receiver)
            require(owner in services, f"{where}: unreviewed receiver of {op}")
            tail = body[call.end():]
            if op == "GetType" and tail.startswith("()"):
                continue
            generic = re.match(r"\s*(<\w+>)?\s*\(", tail)
            require(generic, f"{where}: unrecognized reference to {op}")
            if op == "RaisePlanEventAsync":
                # The listener specializes T explicitly and the worker infers it.
                # Both publish a JobCompletedEvent under the job's own plan.
                actual = re.match(
                    r"\s*(?:<JobCompletedEvent>)?\s*\(\s*message\.Plan\.ScopeIdentifier,\s*"
                    r"message\.Plan\.PlanType,\s*message\.Plan\.PlanId,\s*jobCompletedEvent,\s*"
                    r"(?:CancellationToken\.None|default\(CancellationToken\))\s*\)", tail)
                created = re.search(
                    r"\bvar\s+jobCompletedEvent\s*=\s*new\s+JobCompletedEvent\s*\(", body[:call.start()])
                require(actual and created, f"{where}: unreviewed plan event")
                op += "<T>"
            elif op in OVERLOADS:
                args = re.match(r"\s*\(([\w.]+)\)", tail)
                field = "AgentName" if op == "GetAgentsAsync" else "AgentId"
                require(args and args[1].endswith("." + field), f"{where}: unreviewed overload of {op}")
                op += "/1"
            else:
                require(not generic[1], f"{where}: unreviewed generic call to {op}")
            require(op in services[owner], f"{where}: unknown server member {owner}.{op}")
            sites.append(Site(where, owner, op, "call", receiver))
    direct = {s.key() for s in sites if s.role == "call"}
    inner = {s.key() for s in sites if s.role == "forward"}
    for owner, members in services.items():
        for name, (implementation, declaration) in members.items():
            key = owner, name
            role = "direct" if key in direct else "internal" if key in inner else "unused"
            sites.append(Site(implementation, owner, name, role, declaration))
    return sorted(sites, key=lambda s: (s.ref.split(":")[0], int(s.ref.split(":")[1].split("-")[0]), s))


def check(path: Path, definitions: dict, source: dict[str, list[str]] | None) -> tuple[int, int, int, int]:
    lines = path.read_text().splitlines()
    require(lines and lines[0] == HEADER, f"{path}: invalid server inventory header")
    sites = []
    contracts = {}
    declarations = {}
    for index, line in enumerate(lines[1:], 2):
        label = f"{path}:{index}"
        fields = line.split("\t")
        require(len(fields) == 7 and len(fields[6].strip()) >= 12, f"{label}: missing server obligation")
        entry = Site(*fields[:5])
        require(entry.ref.startswith("src/Runner.") and ".cs:" in entry.ref, f"{label}: invalid server path")
        require(INTERFACE.fullmatch("interface " + entry.owner) and re.fullmatch(
            r"\w+(?:<T>|/[12])?", entry.member), f"{label}: invalid server method")
        if entry.role == "call":
            require(RECEIVERS.get(entry.origin) == entry.owner, f"{label}: incorrect server receiver")
        elif entry.role == "factory":
            require(entry.member in {"CreateService", "GetService"} and
                    entry.origin in {"hostContext", "HostContext"}, f"{label}: invalid server factory")
        elif entry.role == "forward":
            require(entry.origin == "this", f"{label}: invalid server forwarding call")
        else:
            require(entry.role in {"direct", "internal", "unused"} and
                    re.fullmatch(r"src/Runner\.Common/\w+\.cs:\d+-\d+", entry.origin) and
                    entry.origin.split(":")[0] == entry.ref.split(":")[0],
                    f"{label}: invalid server declaration")
            require(entry.key() not in declarations, f"{label}: duplicate server method")
            declarations[entry.key()] = entry.role
        check_anchor(label, entry.ref, fields[5], path.parent, definitions, contracts, source, "server method")
        sites.append(entry)
    require(sites and len(set(sites)) == len(sites), f"{path}: missing or duplicate server site")
    calls = Counter(s.key() for s in sites if s.role == "call")
    forwards = Counter(s.key() for s in sites if s.role == "forward")
    require((calls.keys() | forwards.keys()) <= declarations.keys(), f"{path}: unresolved server call")
    factories = [s for s in sites if s.role == "factory"]
    require({s.owner for s in factories} <= {o for o, _ in declarations}, f"{path}: unresolved server factory")
    for key, role in declarations.items():
        expected = "direct" if calls[key] else "internal" if forwards[key] else "unused"
        require(role == expected, f"{path}: incorrect usage for {key}")
    if source is not None:
        require(sites == detect(source), f"{path}: server inventory differs from pinned source")
    return len(declarations), sum(calls.values()), sum(forwards.values()), len(factories)
