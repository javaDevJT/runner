"""Derive high-traffic member names and omission policies from declarations.

This deliberately small formatter model handles the selected source types
only. A new member, formatter, or value type needs an explicit review.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

from schema import Member
from upstream import require

# Short prefixes keep field identities readable and importantly distinct
# across classes. The two unrelated types named Step need the formatter hint.
OWNERS = {
    "TaskAgentSession": "Session",
    "TaskAgentReference": "Agent",
    "TaskAgentSessionKey": "SessionKey",
    "TaskAgentMessage": "Message",
    "RunnerJobRequestRef": "Ref",
    "BrokerError": "Broker",
    "RunServiceError": "Error",
    "AcquireJobRequest": "Acquire",
    "RenewJobRequest": "Renew",
    "RenewJobResponse": "Lease",
    "CompleteJobRequest": "Complete",
    "StepResult": "Step",
    "Annotation": "Issue",
    "Telemetry": "Telemetry",
    "VariableValue": "Output",
    "ActionReferenceRequestList": "Resolve",
    "ActionReferenceRequest": "Action",
    "TimelineRecordFeedLinesWrapper": "Feed",
    "StepsUpdateRequest": "Updates",
    "Step": "Task",
    "GetSignedDiagnosticLogsURLRequest": "GetDiag",
    "GetSignedJobLogsURLRequest": "GetLog",
    "GetSignedStepLogsURLRequest": "GetStep",
    "GetSignedStepSummaryURLRequest": "GetSummary",
    "StepLogsMetadataCreate": "StepLog",
    "JobLogsMetadataCreate": "JobLog",
    "StepSummaryMetadataCreate": "Summary",
    "CreateMetadataResponse": "Receipt",
    "GetSignedStepSummaryURLResponse": "SignedSummary",
    "GetSignedStepLogsURLResponse": "SignedStep",
    "GetSignedJobLogsURLResponse": "SignedLog",
    "GetSignedDiagnosticLogsURLResponse": "SignedDiag",
}
# The second projection adds every remaining typed direct response,
# related nested values, inner listener messages and job context fields.
INCOMING = {
    "GitHubRunnerRegisterToken": "RegisterToken",
    "GitHubAuthResult": "Tenant",
    "ListRunnersResponse": "List",
    "Runner": "Runner",
    "Runner.Authorization": "Admin",
    "RunnerGroup": "Group",
    "RunnerGroupList": "Groups",
    "VssOAuthTokenResponse": "Grant",
    "ConnectionData": "Discovery",
    "ActionDownloadInfoResponseCollection": "Resolved",
    "ActionDownloadInfoResponse": "Item",
    "ActionDownloadAuthenticationResponse": "Download",
    "ActionDownloadPackageDetailsResponse": "Package",
    "ActionDownloadResolutionError": "Failure",
    "ActionDownloadResolutionErrorCollection": "Failures",
    "AgentJobRequestMessage": "Job",
    "JobResources": "Jobs",
    "WorkspaceOptions": "Workspace",
    "DebuggerTunnelInfo": "Debug",
    "TaskOrchestrationPlanReference": "Plan",
    "ActionsEnvironmentReference": "Environment",
    "ServiceEndpoint": "Endpoint",
    "EndpointAuthorization": "Credentials",
    "TimelineReference": "Root",
    "MaskHint": "Mask",
    "Step": "Step",
    "JobStep": "Action",
    "ActionStep": "Uses",
    "RepositoryPathReference": "Repository",
    "ContainerRegistryReference": "Container",
    "ScriptReference": "Script",
    "ActionStepDefinitionReference": "Reference",
    "BrokerMigrationMessage": "Migrate",
    "JobCancelMessage": "Cancel",
    "RunnerRefreshConfigMessage": "Refresh",
    "RunnerRefreshMessage": "Release",
    "AgentRefreshMessage": "Upgrade",
    "HostedRunnerShutdownMessage": "Shutdown",
}
VALUE_TYPES = {"AnnotationLevel", "bool", "Boolean", "Guid", "int", "long", "Int64",
               "Int32", "ushort", "DateTime", "ActionSourceType", "DeploymentFlags", "StepType"}
REFERENCE_TYPES = {"string", "String", "Byte[]", "string[]", "ReferenceLinks",
                   "BrokerMigrationMessage", "TaskAgentSessionKey", "ActionDownloadAuthenticationResponse",
                   "ActionDownloadPackageDetailsResponse", "ActionsEnvironmentReference", "DebuggerTunnelInfo",
                   "EndpointAuthorization", "IC.Identity", "JObject", "LocationServiceData", "TemplateToken",
                   "Uri", "WorkspaceOptions"}


@dataclass(frozen=True)
class Field:
    slot: str
    key: str
    mode: str
    source: str


def inclusion(member: Member) -> str:
    if "EmitDefaultValue=false" not in member.settings.split(","):
        return "Include"
    if member.kind in VALUE_TYPES:
        return "NonDefault"
    require(member.kind in REFERENCE_TYPES or member.kind.endswith("?") or
            member.kind.startswith(("List<", "IList<", "Dictionary<", "IDictionary<")),
            f"{member.source}: unreviewed reference or value type {member.kind}")
    return "NonNull"


def key(member: Member) -> str:
    # VSS camel casing and explicit lower-case names. For these particular
    # members only IV and OSDescription have uppercase runs at the start.
    name = member.name
    if member.style == "snake_case":
        return re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name).lower()
    if name in {"IV", "OSDescription"}:
        return name[:2].lower() + name[2:]
    require(not name[:2].isupper(), f"review formatter for {member.source}: {name}")
    return name[:1].lower() + name[1:]


def select(declarations: list[Member]) -> list[Field]:
    fields = []
    required = set(OWNERS)
    for member in declarations:
        if member.owner not in OWNERS or (member.owner == "Step" and member.style != "snake_case"):
            continue
        require(member.attribute == "DataMember", f"review new serializer for {member.source}")
        required.discard(member.owner)
        identity = OWNERS[member.owner] + member.member.replace("m_links", "Links")
        fields.append(Field(identity, key(member), inclusion(member), member.source))
    require(not required and len(fields) == len({f.slot for f in fields}) == 142,
            f"review direct member set and name collisions, missing {sorted(required)}")
    return fields


def incoming(declarations: list[Member]) -> list[Field]:
    fields = []
    required = set(INCOMING)
    for m in declarations:
        # Several parser types have the same names as dispatched steps.
        if m.owner not in INCOMING or m.source.startswith("src/Sdk/WorkflowParser/") or m.style == "snake_case":
            continue
        if m.attribute in {"IgnoreDataMember", "JsonIgnore"}:
            continue
        # The admin JSON specifies both attributes on each RunnerGroup
        # property. Model the explicit JSON name, including "default".
        if m.owner == "RunnerGroup" and m.attribute == "DataMember":
            continue
        require(m.attribute in {"DataMember", "JsonProperty"}, f"review new serializer for {m.source}")
        require(m.attribute != "JsonProperty" or m.settings == "-", f"review JSON inclusion for {m.source}")
        if m.owner == "Step" and m.member == "Enabled":
            require("DefaultValue=true" in m.settings.split(","), "review Step.Enabled default")
        required.discard(m.owner)
        name = m.member.removeprefix("m_")
        slot = INCOMING[m.owner] + name[0].upper() + name[1:]
        fields.append(Field(slot, key(m), inclusion(m), m.source))
    require(not required and len(fields) == len({f.slot for f in fields}) == 156,
            f"review incoming members and name collisions, missing {sorted(required)}")
    return fields


def antt(fields: list[Field], package: str = "fields") -> str:
    result = [
        "-- Generated by dto.py from members.tsv. Comments identify the upstream declarations.",
        "from RattleGenerated.Prelude use List, ℕ, [], ◌∷◌, true, false, Bool",
    ]
    if package == "fields":
        result += ["from Rattle.fields.types use Field, Mode, State, Include, NonNull, NonDefault,",
                   "    Nil, DefaultScalar, Empty, Present,"]
    else:
        result += ["from Rattle.fields.types use Mode, Include, NonNull, NonDefault",
                   f"from Rattle.{package}.types use Field,"]
    names = [field.slot for field in fields]
    result.extend("    " + ", ".join(names[i:i+4]) + ("," if i+4 < len(names) else "")
                  for i in range(0, len(names), 4))
    result += ["", "abbrev pub mode : Field → Mode"]
    result.extend(f"mode {field.slot} = {field.mode}" for field in fields)
    result += ["", "abbrev pub key : Field → List ℕ"]
    for field in fields:
        octets = ", ".join(map(str, field.key.encode("ascii")))
        result.append(f"key {field.slot} = [ {octets} ] -- {field.key} {field.source}")
    if package == "fields":
        result += [
            "", "abbrev pub selected : Mode → State → Bool",
            "selected Include _ = true",
            "selected _ Nil = false",
            "selected NonDefault DefaultScalar = false",
            "selected _ _ = true",
        ]
    return "\n".join(result) + "\n"


def check(directory: Path, declarations: list[Member]) -> int:
    fields = select(declarations)
    require(antt(fields) == (directory / "specs/Lib.antt").read_text(),
            "field specifications disagree with serializer declarations")
    return len(fields)


# CheckResult is serialized by StringUtil without member annotations.
# Keep this list separate from the attributes counted by schema.extract.
PROBE_SOURCE = "src/Runner.Worker/JobExtension.cs"
PROBE_FIELDS = (
    ("string", "EndpointUrl"), ("string[]", "EndpointIPs"), ("DateTime", "StartTime"),
    ("string", "StatusCode"), ("string", "RequestId"), ("int", "HttpRequestDurationInMs"),
    ("int", "DNSResolutionDurationInMs"), ("string", "DNSError"),
)


def check_probe_fields(path: Path, source: dict[str, list[str]] | None) -> int:
    """Check implicit property order, types, constructor and camel-cased telemetry names."""
    if source is not None:
        text = "\n".join(source[PROBE_SOURCE])
        blocks = re.findall(r"(?ms)^( *)private class CheckResult\s*\{(.*?)^\1\}", text)
        require(len(blocks) == 1, f"{PROBE_SOURCE}: expected one CheckResult declaration")
        body = " ".join(blocks[0][1].split())
        ctor = "public CheckResult() { StartTime = DateTime.UtcNow; }"
        declarations = [f"public {kind} {name} {{ get; set; }}" for kind, name in PROBE_FIELDS]
        require(body == " ".join([ctor, *declarations]), f"{PROBE_SOURCE}: CheckResult shape changed")

    # Json.NET lowercases an initial acronym, retaining the capital that
    # begins the next word (DNSResolution -> dnsResolution).
    terms = []
    for i, (_, name) in enumerate(PROBE_FIELDS):
        acronym = re.match(r"[A-Z]+(?=[A-Z][a-z]|$)", name)
        end = acronym.end() if acronym else 1
        key = name[:end].lower() + name[end:]
        spelling = ", ".join(str(byte) for byte in key.encode("ascii"))
        terms.append(f"cond (eqb i {i}) (Some [ {spelling} ])")
    expected = " (".join(terms) + " None" + ")" * (len(terms) - 1)
    clauses = re.findall(r"(?m)^field i =\n((?:[ \t]+[^\n]+\n)+)", path.read_text())
    require(len(clauses) == 1 and " ".join(clauses[0].split()) == expected,
            f"{path}: CheckResult names disagree with the telemetry contract")
    return len(terms)


def check_incoming(directory: Path, declarations: list[Member], payloads: set[str]) -> int:
    missing = {name[1:] for name in payloads if name.startswith("@")} - set(OWNERS) - set(INCOMING)
    require(not missing, f"unmodeled direct wire types: {sorted(missing)}")
    fields = incoming(declarations)
    require(antt(fields, "incoming") == (directory / "specs/Lib.antt").read_text(),
            "incoming specifications disagree with serializer declarations")
    return len(fields)
