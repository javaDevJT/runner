"""Require a typed member contract for each active VSS object payload.

The reviewed sets include the base classes of inherited SDK objects and
selected nested types. Dynamic property bags and primitive/stream bodies
have no fixed list of member names. Their framing belongs to encoding.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

import dto
from schema import Member
from upstream import require
from vss import Location

OWNERS = {
    "queue_fields": {
        "TaskAgent": "Agent",
        "TaskAgentPool": "Pool",
        "TaskAgentPoolReference": "PoolRef",
        "TaskAgentJobRequest": "Request",
        "AgentLabel": "Label",
        "TaskAgentPublicKey": "Key",
        "TaskAgentAuthorization": "Authorization",
        "PackageMetadata": "Package",
        "TrimmedPackageMetadata": "Trim",
        "PackageVersion": "Version",
        "TaskOrchestrationOwner": "Owner",
        "ServiceConnectivityCheckInput": "Health",
        "ServiceConnectivityCheckResult": "Check",
        "BrokerWebSocketProbeResult": "Probe",
        "DiagnosticLogMetadata": "Diagnostic",
    },
    "timeline_fields": {
        "Timeline": "Timeline",
        "TimelineRecord": "Record",
        "TimelineRecordLogLine": "Line",
        "TimelineAttempt": "Attempt",
        "TaskLog": "Log",
        "TaskLogReference": "LogRef",
        "TaskAttachment": "Attachment",
        "Issue": "Issue",
        "ActionsStepTelemetry": "ActionMetric",
        "JobEvent": "Event",
        "JobAssignedEvent": "Assigned",
        "JobCompletedEvent": "Completed",
        "JobTelemetry": "Metric",
        "TaskEvent": "Task",
        "ActionReference": "Reference",
        "ActionReferenceList": "Resolve",
        "ActionDownloadInfo": "Download",
        "ActionDownloadInfoCollection": "DownloadSet",
        "ActionDownloadAuthentication": "Auth",
        "ActionDownloadPackageDetails": "Package",
        "Artifact": "Artifact",
        "ActionsStorageArtifact": "Storage",
        "CreateActionsStorageArtifactParameters": "StorageRequest",
        "CreateArtifactParameters": "Create",
        "FileContainerItem": "File",
        "SignedUrl": "Signed",
    },
    "discovery_fields": {
        "IdentityBase": "Identity",
        "IdentityDescriptor": "Descriptor",
        "ReadOnlyIdentityDescriptor": "Frozen",
        "AccessMapping": "Access",
        "LocationServiceData": "Discovery",
        "LocationMapping": "Mapping",
        "ServiceDefinition": "Service",
        "ReferenceLink": "Link",
        "ApiResourceLocation": "Location",
        "ApiResourceVersion": "Version",
        "VssJsonCollectionWrapperBase": "Collection",
        "VssJsonCollectionWrapper": "Wrapper",
        "WrappedException": "Error",
        "AccessCheckException": "AccessError",
    },
}
COUNTS = {"queue_fields": 98, "timeline_fields": 140, "discovery_fields": 89}
# The other SDK operations use strings, raw data or a transport result.
PLAIN = {"-", "string", "stream", "Stream", "octet-stream", "HttpResponseMessage"}
SCALARS = {"JobTelemetryType", "InheritLevel", "RelativeToSetting", "ServiceStatus"}
REFERENCES = {
    "PackageVersion", "PropertiesCollection", "TaskAgentAuthorization", "TaskAgentJobRequest",
    "TaskAgentPublicKey", "TaskAgentReference", "TaskOrchestrationOwner", "ActionDownloadAuthentication",
    "ActionDownloadPackageDetails", "byte[]", "IdentityDescriptor",
}


@dataclass(frozen=True)
class Property:
    slot: str
    name: str | None
    mode: str | None
    required: bool
    source: str


def payloads(locations: list[Location]) -> set[str]:
    """Unwrap the collection adapters in the reviewed operation inventory."""
    objects = set()
    for operation in locations:
        if not operation.active:
            continue
        for raw in (operation.body, operation.response):
            if raw in PLAIN:
                continue
            item = raw
            while container := re.fullmatch(r"(List|IEnumerable|VssJsonCollectionWrapper)<(.+)>", item):
                if container[1] == "VssJsonCollectionWrapper":
                    objects.add(container[1])
                item = container[2]
            objects.add(item.removeprefix("Pipelines."))
    return objects


def policy(member: Member) -> str:
    if "EmitDefaultValue=false" not in member.settings.split(","):
        return "Include"
    if member.kind in SCALARS:
        return "NonDefault"
    if member.kind in REFERENCES or member.kind.startswith(("HashSet<", "ISet<", "ICollection<")):
        return "NonNull"
    return dto.inclusion(member)


def select(package: str, members: list[Member]) -> list[Property]:
    prefixes = OWNERS[package]
    fields = []
    missing = set(prefixes)
    for m in members:
        if m.owner not in prefixes:
            continue
        require(m.attribute in {"DataMember", "IgnoreDataMember"} and m.style == "formatter",
                f"{m.source}: review VSS formatter for {m.owner}")
        missing.discard(m.owner)
        name = m.member.removeprefix("m_")
        slot = prefixes[m.owner] + name[0].upper() + name[1:]
        if m.owner == "VssJsonCollectionWrapper":
            require(m.kind in {"IEnumerable", "T"}, f"{m.source}: review VSS wrapper variant")
            slot += "Generic" if m.kind == "T" else "Enumerable"
        if m.attribute == "IgnoreDataMember":
            fields.append(Property(slot, None, None, False, m.source))
        else:
            fields.append(Property(slot, dto.key(m), policy(m), "IsRequired=true" in m.settings.split(","), m.source))
    require(not missing and len(fields) == len({f.slot for f in fields}) == COUNTS[package],
            f"{package}: review VSS member count and name collisions, missing {sorted(missing)}")
    return fields


def antt(package: str, fields: list[Property]) -> str:
    lines = [
        "-- Derived from the pinned DataMember and IgnoreDataMember attributes.",
        "from RattleGenerated.Prelude use Bool, List, ℕ, [], ◌∷◌, true, false, Option, None, Some, cond",
        "from Rattle.fields.types use Mode, State, Include, NonNull, NonDefault",
        "from Rattle.fields.specs use selected",
        f"from Rattle.{package}.types use Field,",
    ]
    names = [f.slot for f in fields]
    lines.extend("    " + ", ".join(names[i:i+4]) + ("," if i+4 < len(names) else "")
                 for i in range(0, len(names), 4))
    lines += ["", "abbrev pub member : Field → Option (Mode × Bool × List ℕ)"]
    for field in fields:
        if field.name is None:
            lines.append(f"member {field.slot} = None -- ignored {field.source}")
        else:
            octets = ", ".join(map(str, field.name.encode("ascii")))
            required = "true" if field.required else "false"
            lines.append(f"member {field.slot} = Some ({field.mode}, {required}, [ {octets} ])"
                         f" -- {field.name} {field.source}")
    lines += [
        "", "abbrev pub emitted : Field → State → Option (List ℕ)",
        "emitted field state = elim (member field) [",
        "    Some (mode, _, key) ↦ cond (selected mode state) (Some key) None",
        "  | None ↦ None", "]",
    ]
    return "\n".join(lines) + "\n"


def check(root: Path, members: list[Member], locations: list[Location]) -> int:
    covered = set(dto.OWNERS) | set(dto.INCOMING) | set().union(*OWNERS.values())
    missing = payloads(locations) - covered
    require(not missing, f"unmodeled VSS object payloads: {sorted(missing)}")
    count = 0
    for package in OWNERS:
        fields = select(package, members)
        require(antt(package, fields) == (root / package / "specs/Lib.antt").read_text(),
                f"{package}: specifications disagree with VSS declarations")
        count += len(fields)
    return count
