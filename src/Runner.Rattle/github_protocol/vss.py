"""Translate the SDK's VSS location declarations into a reviewable wire table.

This is specific to the pinned C# generator. Unrecognized declarations fail the
check. The Rattle implementations are handwritten, never generated here.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

from upstream import require, source_range

BASE = "src/Sdk/"
CLIENTS = (
    "DTGenerated/Generated/TaskAgentHttpClientBase.cs",
    "DTGenerated/Generated/TaskHttpClientBase.cs",
    "PipelinesWebApi/Generated/PipelinesHttpClientBase.cs",
    "DTWebApi/WebApi/TaskAgentHttpClient.cs",
    "DTWebApi/WebApi/ActionsRunServerHttpClient.cs",
)
# The listener never invokes these generated operations. Also skip the four
# project-scoped pipeline overloads. The artifact plugins pass pipelineId/runId.
UNUSED = {"GetAgent", "UpdateAgent", "DeleteAgentRequest", "RefreshAgent",
          "RefreshAgents", "SendMessage"}
RESOURCES = {
    "e298ef32-5878-4cab-993c-043836571f42": "Agents",
    "fc825784-c92a-4299-9221-998a02d1b54f": "Requests",
    "c3a054f6-7a8a-49c0-944e-3a8e5d7adfd7": "Messages",
    "8ffcd551-079c-493a-9c02-54346299d144": "Packages",
    "a8c47e17-4d56-4a56-92bb-de7ea7dc65be": "Pools",
    "134e239e-2df3-4794-a6f6-24f1f19ec8dc": "Sessions",
    "8cc1b02b-ae49-4516-b5ad-4f9b29967c30": "UpdateState",
    "13b5d709-74aa-470b-a8e9-bf9f3ded3f18": "RunnerConfig",
    "7898f959-9cdf-4096-b29e-7f293031629e": "Attachments",
    "858983e4-19bd-4c5e-864c-507b59b58b12": "Feeds",
    "46f5667d-263a-4684-91b1-dff7fdcf64e2": "Logs",
    "8893bc5b-35b2-4be7-83cb-99e683551db4": "Records",
    "83597576-cc2c-453c-bea6-2882ae6a1653": "Timelines",
    "27d7f831-88c1-4719-8ca1-6a061dad90eb": "Actions",
    "85023071-bd5e-4438-89b0-2a5bf362a19d": "Artifacts",
    "25adab70-1379-4186-be8e-b643061ebe3a": "JobMessages",
    "557624af-b29e-4c20-8ab0-0399d2204f3f": "PlanEvents",
    "d810a47d-f4f4-4a62-a03f-fa1860585c4c": "Services",
    "e4f5c81e-e250-447b-9fef-bd48471bea5e": "Containers",
}


@dataclass(frozen=True)
class Location:
    operation: str
    method: str
    guid: str
    version: str
    route: str
    query: str
    body: str
    response: str
    source: str

    @property
    def active(self) -> bool:
        return self.operation not in UNUSED and not self.route.startswith("project,")

    def line(self) -> str:
        return "\t".join(("runner" if self.active else "sdk-only", *vars(self).values()))


def extract(source: dict[str, list[str]]) -> list[Location]:
    rows = []
    for relative in CLIENTS:
        path = BASE + relative
        lines = source[path]
        for index, line in enumerate(lines):
            if "new HttpMethod(" not in line:
                continue
            start = max(n for n in range(index) if lines[n].startswith("        public "))
            end = next(n for n in range(index, len(lines)) if lines[n] == "        }")
            code = "\n".join(lines[start:end])
            anchor = f"{path}:{start + 1}-{end + 1}"

            def one(pattern: str) -> str:
                hits = re.findall(pattern, code)
                require(len(hits) == 1, f"cannot extract {pattern!r} from {anchor}")
                return hits[0]

            operation = one(r"^\s*public .+? (\w+)Async\(")
            response = re.search(r"\bTask<(.+)> \w+Async", lines[start])
            method = one(r'new HttpMethod\("([A-Z]+)"\)')
            guid = one(r'Guid locationId = new Guid\("([a-f0-9-]+)"\)')
            route = re.findall(r"routeValues = new \{ (.+?) \};", code)
            require(len(re.findall(r"\brouteValues\s*=", code)) == len(route) <= 1,
                    f"unrecognized route object at {anchor}")
            keys = []
            if route:
                for entry in route[0].split(", "):
                    name, value = entry.split(" = ")
                    require(name == value, f"unexpected route mapping at {anchor}")
                    keys.append(name)
            query = re.findall(r'queryParams.Add\("([^"]+)"', code)
            require(len(query) == len(re.findall(r"\bqueryParams\.\w+\s*\(", code)),
                    f"unknown query operation at {anchor}")
            body = "-"
            if "HttpContent content" in code:
                body = ("octet-stream" if "new StreamContent(" in code else
                        one(r"new ObjectContent<(.+)>\("))
            version = one(r"version: new ApiResourceVersion\(([\d.]+, \d+)\)").replace(", ", ".")
            rows.append(Location(operation, method, guid, version, ",".join(keys) or "-",
                                 ",".join(query) or "-", body, response[1] if response else "-", anchor))

    # These calls use named constants instead of the generator's uniform shape.
    # The GET for service definitions is distinct from GET _apis/connectionData.
    web = BASE + "WebApi/WebApi/"
    ids = "\n".join(source[web + "ResourceLocationIds.cs"])
    task_ids = "\n".join(source[BASE + "DTWebApi/WebApi/TaskResourceIds.cs"])
    plan = re.search(r'Guid PlanEvents = new Guid\("\{([A-F0-9-]+)\}"\)', task_ids)[1].lower()
    service = re.search(r'Guid ServiceDefinitions = new Guid\("\{([A-F0-9-]+)\}"\)', ids)[1].lower()
    container = re.search(r'FileContainerIdString = "([A-F0-9-]+)"', ids)[1].lower()
    rows += [
        Location("RaisePlanEvent", "POST", plan, "2.0.1", "scopeIdentifier,hubName,planId",
                 "-", "JobEvent", "-", BASE + "DTWebApi/WebApi/TaskHttpClient.cs:117-152"),
        Location("GetServiceDefinition", "GET", service, "1.0.0", "serviceType,identifier",
                 "allowFaultIn,previewFaultIn", "-", "ServiceDefinition",
                 web + "HttpClients/LocationHttpClient.cs:77-121"),
        Location("QueryContainerItems", "GET", container, "1.0.4", "containerId",
                 "itemPath,includeDownloadTickets,isShallow,scope", "-", "List<FileContainerItem>",
                 web + "HttpClients/FileContainerHttpClient.cs:79-102"),
        Location("UploadFile", "PUT", container, "1.0.4", "containerId", "itemPath,scope",
                 "stream", "HttpResponseMessage", web + "HttpClients/FileContainerHttpClient.cs:111-431"),
        Location("DownloadFile", "GET", container, "1.0.4", "containerId", "itemPath,scope",
                 "-", "Stream", web + "HttpClients/FileContainerHttpClient.cs:433-537"),
    ]
    return rows


def table(rows: list[Location]) -> str:
    header = "use\toperation\tverb\tlocation\tversion\troute\tquery\tbody\tresponse\tsource\n"
    return header + "".join(row.line() + "\n" for row in rows)


def antt(rows: list[Location]) -> str:
    """Exact clauses for operation -> verb, resource, API and resource version.

    The GUID is interpreted as its canonical lowercase ASCII representation.
    The route and query columns document the SDK inputs, including optional
    fields. They are checked against C# separately from version negotiation.
    """
    ops = [row for row in rows if row.active]
    require(len(ops) == len({row.operation for row in ops}), "ambiguous runner location")
    verbs = sorted({row.method.title() for row in ops})
    names = [row.operation for row in ops] + list(RESOURCES.values()) + verbs
    result = [
        "-- Generated by vss.py from the reviewed location table. Do not edit by hand.",
        "from RattleGenerated.Prelude use List, ℕ, [], ◌∷◌",
        "from Rattle.locations.types use Operation, Resource, Verb,",
    ]
    result.extend("    " + ", ".join(names[i:i + 5]) + ("," if i + 5 < len(names) else "")
                  for i in range(0, len(names), 5))
    result += ["", "abbrev pub descriptor : Operation → Verb × Resource × (ℕ × ℕ × ℕ)"]
    for row in ops:
        version = row.version.replace(".", ", ")
        result.append(f"descriptor {row.operation} = ({row.method.title()}, "
                      f"{RESOURCES[row.guid]}, ({version}))")
    result += ["", "abbrev pub guid : Resource → List ℕ"]
    for value, name in RESOURCES.items():
        result.append(f"guid {name} = [ " + ", ".join(str(c) for c in value.encode()) + " ]")
    return "\n".join(result) + "\n"


PAYLOADS = {
    "-": "Empty", "TaskAgent": "Agent", "List<TaskAgent>": "Agents",
    "TaskAgentJobRequest": "QueueRequest", "TaskAgentMessage": "Message",
    "PackageMetadata": "Package", "List<PackageMetadata>": "Packages",
    "List<TaskAgentPool>": "Pools", "TaskAgentSession": "Session", "string": "Config",
    "octet-stream": "Binary", "TaskAttachment": "Attachment", "TimelineRecordFeedLinesWrapper": "Feed",
    "TaskLog": "Log", "VssJsonCollectionWrapper<IEnumerable<TimelineRecord>>": "WrappedRecords",
    "List<TimelineRecord>": "RecordList", "Timeline": "Timeline", "ActionReferenceList": "ActionList",
    "ActionDownloadInfoCollection": "Downloads", "CreateArtifactParameters": "CreateParameters",
    "Artifact": "Artifact", "Pipelines.AgentJobRequestMessage": "Job", "JobEvent": "PlanEvent",
    "ServiceDefinition": "Service", "List<FileContainerItem>": "FileList",
    "stream": "Upload", "HttpResponseMessage": "Response", "Stream": "Download",
}


def shapes(rows: list[Location]) -> str:
    """Project every declared route, query slot and SDK body onto a typed signature."""
    active = [row for row in rows if row.active]
    for row in active:
        for role, column in (("route", row.route), ("query", row.query)):
            slots = [] if column == "-" else column.split(",")
            require(len(slots) <= 7 and all(re.fullmatch(r"\$?[A-Za-z][A-Za-z0-9]*", s) for s in slots),
                    f"review {role} projection for {row.operation}")
            folded = [s.lower() for s in slots]
            if role == "route":
                folded.extend(("area", "resource"))
            require(len(folded) == len(set(folded)),
                    f"duplicate {role} name in {row.operation}")
    names = sorted({key for row in active for column in (row.route, row.query)
                    for key in column.split(",") if key != "-"})
    keys = {k: "K" + k.lstrip("$")[0].upper() + k.lstrip("$")[1:] for k in names}
    require(len(keys) == len(set(keys.values())), "ambiguous parameter key")
    require({s for row in active for s in (row.body, row.response)} == set(PAYLOADS)
            and len(PAYLOADS) == len(set(PAYLOADS.values())), "review VSS payload types")
    lines = [
        "-- Derived from the active SDK operations in locations.tsv.",
        "from RattleGenerated.Prelude use List, Option, Some, None, cond, eqb, ℕ, [], ◌∷◌",
    ]
    for package, imports in (
        ("locations", ["Operation", *(row.operation for row in active)]),
        ("vss_shape", ["Key", "Payload", *keys.values(), *PAYLOADS.values()]),
    ):
        lines.append(f"from Rattle.{package}.types use")
        lines.extend("    " + ", ".join(imports[i:i+5]) + ("," if i+5 < len(imports) else "")
                     for i in range(0, len(imports), 5))
    lines += ["", "abbrev pub spelling : Key → List ℕ"]
    for name, key in keys.items():
        octets = ", ".join(map(str, name.encode("ascii")))
        lines.append(f"spelling {key} = [ {octets} ] -- {name}")
    for role in ("route", "query"):
        lines += ["", f"abbrev pub {role} : Operation → ℕ → Option Key"]
        for row in active:
            column = getattr(row, role)
            if column == "-":
                lines.append(f"{role} {row.operation} _ = None")
                continue
            tests = [f"cond (eqb n {i}) (Some {keys[key]})" for i, key in enumerate(column.split(","))]
            lines.append(f"{role} {row.operation} n = " + " (".join(tests) + " None" + ")" * (len(tests)-1))
    lines += ["", "abbrev pub payloads : Operation → Payload × Payload"]
    for row in active:
        lines.append(f"payloads {row.operation} = ({PAYLOADS[row.body]}, {PAYLOADS[row.response]})")
    return "\n".join(lines) + "\n"


def check_shapes(directory: Path, rows: list[Location]) -> None:
    require(shapes(rows) == (directory / "specs/Lib.antt").read_text(),
            "VSS route, query or payload signatures differ from the SDK")


def response_proof(rows: list[Location]) -> str:
    """Independently select the response reader for each active method from its C# return type."""
    modes = {"-": "Ignore", "HttpResponseMessage": "RawUpload", "Stream": "RawDownload",
             "string": "Envelope", "Pipelines.AgentJobRequestMessage": "JobMessage"}
    tests = []
    for row in rows:
        if row.active:
            mode = "Envelope" if row.response.startswith("List<") else modes.get(row.response, "Typed")
            tests.append(f"(reader {row.operation} ≡ {mode})")
    require(len(tests) == 32, "review client response reader coverage")
    return "pub response_types :\n    " + " ×\n    ".join(tests)


def check_responses(directory: Path, rows: list[Location]) -> None:
    require((directory / "proofs/Lib.antt").read_text().count("\n" + response_proof(rows) + "\n") == 1,
            "VSS response theorem differs from the declared SDK types")


def check(directory: Path, source: dict[str, list[str]] | None) -> list[Location]:
    baseline = (directory / "locations.tsv").read_text()
    rows = [Location(*line.split("\t")[1:]) for line in baseline.splitlines()[1:]]
    require(len(rows) == 42 and table(rows) == baseline, "invalid VSS table or use classification")
    require({x.guid for x in rows if x.active} == set(RESOURCES), "unaccounted VSS resource")
    for row in rows:
        source_range(row.source, source)
    if source is not None:
        require(table(extract(source)) == baseline, "VSS table differs from pinned SDK declarations")
    require(antt(rows) == (directory / "specs/Lib.antt").read_text(),
            "VSS AnTT clauses differ from the reviewed wire table")
    return rows
