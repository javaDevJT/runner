"""Other declarations on the runner's configuration, job and debugger boundaries.

The normal DTO checks own the outer request and response objects. These
projections keep identically named parser-only classes out of the job model.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import dto
import vss_payload
from schema import Member
from upstream import require

NESTED = {
    "RunnerSettings": "Settings",
    "TemplateValidationError": "Validation",
    "BasicExpressionToken": "Expression",
    "BooleanToken": "BoolToken",
    "ExpressionToken": "BaseExpression",
    "MappingToken": "Mapping",
    "NumberToken": "NumberToken",
    "SequenceToken": "Sequence",
    "StringToken": "TextToken",
    "TemplateToken": "Token",
    "AgentJobRequestMessage": "Job",
    "BackgroundStepControl": "Control",
    "ArrayContextData": "Array",
    "BooleanContextData": "BoolContext",
    "CaseSensitiveDictionaryContextData": "Exact",
    "CaseSensitiveDictionaryContextData.DictionaryContextDataPair": "ExactPair",
    "DictionaryContextData": "Map",
    "DictionaryContextData.DictionaryContextDataPair": "MapPair",
    "NumberContextData": "NumberContext",
    "PipelineContextData": "Context",
    "StringContextData": "TextContext",
    "ExpressionValue": "Parameter",
    "Resource": "Resource",
    "ResourceReference": "Reference",
    "ServiceEndpointReference": "Endpoint",
    "Snapshot": "Snapshot",
    "TaskOrchestrationPlanReference": "Plan",
}


def nested(members: list[Member]) -> list[vss_payload.Property]:
    fields = []
    for m in members:
        if m.owner not in NESTED or m.source.startswith("src/Sdk/WorkflowParser/"):
            continue
        if m.owner in {"AgentJobRequestMessage", "TaskOrchestrationPlanReference"} and m.attribute == "DataMember":
            continue  # Already part of incoming.
        require(m.attribute in {"DataMember", "IgnoreDataMember"} and m.style == "formatter",
                f"{m.source}: unexpected nested member")
        name = m.member.removeprefix("m_")
        if name == "_isHostedServer":
            name = "StoredHosted"
        slot = NESTED[m.owner] + name[:1].upper() + name[1:]
        if m.attribute == "IgnoreDataMember":
            fields.append(vss_payload.Property(slot, None, None, False, m.source))
            continue
        if m.kind in {"Double", "ulong"}:
            mode = "NonDefault"
        elif m.kind in {"ServiceEndpointReference", "ResourceProperties", "ExpressionValue<String>", "T"}:
            # ResourceReference.Name uses the String specialization of ExpressionValue<T>.
            mode = "NonNull"
        else:
            mode = dto.inclusion(m)
        require(m.settings == ("-" if mode == "Include" else "EmitDefaultValue=false"),
                f"{m.source}: review declared nested defaults")
        fields.append(vss_payload.Property(slot, dto.key(m), mode, False, m.source))
    require(len(fields) == len({f.slot for f in fields}) == 62, "unexpected nested field set")
    return fields


@dataclass(frozen=True)
class DebugField:
    slot: str
    name: str
    local_ignore: bool
    source: str


def debugger(members: list[Member]) -> list[DebugField]:
    fields = []
    ignore = "NullValueHandling=NullValueHandling.Ignore"
    for m in members:
        if not m.source.startswith("src/Runner.Worker/Dap/DapMessages.cs:"):
            continue
        require(m.attribute == "JsonProperty" and m.settings in {"-", ignore} and m.style == "formatter",
                f"{m.source}: review debugger member")
        fields.append(DebugField(m.owner + m.member, m.name, m.settings == ignore, m.source))
    require(len(fields) == len({f.slot for f in fields}) == 154, "unexpected debugger field set")
    return fields


@dataclass(frozen=True)
class EnumValue:
    slot: str
    name: str
    number: int
    source: str


def enums(members: list[Member]) -> list[EnumValue]:
    # The step and reference discriminators use DataMember on enum constants.
    # All members of the three implicits are annotated, in declaration order.
    next_value = Counter()
    values = []
    for m in members:
        if m.attribute != "EnumMember" and m.owner not in {"StepType", "ActionSourceType"}:
            continue
        require(m.settings == "-" and m.style == "formatter", f"{m.source}: review enum formatting")
        if m.kind == "implicit":
            require(m.owner in {"TimelineRecordState", "HookCommand", "JWTAlgorithm"},
                    f"{m.source}: review numbering of {m.owner}")
            number = next_value[m.owner]
        else:
            number = int(m.kind, 0)
        next_value[m.owner] = number + 1
        values.append(EnumValue(m.owner + m.member, m.name, number, m.source))
    require(len(values) == len({e.slot for e in values}) == 72, "unexpected enum declarations")
    return values


def declaration_spec(rows: list[DebugField] | list[EnumValue], *, dap: bool) -> str:
    package, kind = ("dap_fields", "Field") if dap else ("enum_values", "Member")
    lines = [
        "-- From the pinned serializer declarations, in source order.",
        "from RattleGenerated.Prelude use Bool, ℕ, List, true, false, [], ◌∷◌, Option, None, Some",
        f"from Rattle.{package}.types use {kind},",
    ]
    names = [row.slot for row in rows]
    lines.extend("    " + ", ".join(names[i:i+3]) + ("," if i+3 < len(names) else "")
                 for i in range(0, len(names), 3))
    value_type = "Bool" if dap else "ℕ"
    lines += ["", f"abbrev pub declaration : {kind} → {value_type} × List ℕ"]
    for row in rows:
        octets = ", ".join(map(str, row.name.encode("ascii")))
        if isinstance(row, DebugField):
            tag = str(row.local_ignore).lower()
        else:
            tag = str(row.number)
        lines.append(f"declaration {row.slot} = ({tag}, [ {octets} ]) -- {row.name} {row.source}")
    if dap:
        lines += ["", "abbrev pub sent : Field → Bool → Option (List ℕ)",
                  "sent _ true = None", "sent field false = Some (declaration field).1"]
    return "\n".join(lines) + "\n"


def check(root: Path, members: list[Member]) -> int:
    fields = nested(members)
    require(vss_payload.antt("nested_fields", fields) == (root / "nested_fields/specs/Lib.antt").read_text(),
            "nested job or configuration field contracts differ from the pinned declarations")
    debug = debugger(members)
    require(declaration_spec(debug, dap=True) == (root / "dap_fields/specs/Lib.antt").read_text(),
            "debugger fields differ from the pinned declarations")
    values = enums(members)
    require(declaration_spec(values, dap=False) == (root / "enum_values/specs/Lib.antt").read_text(),
            "enum values differ from the pinned declarations")
    return len(fields) + len(debug) + len(values)
