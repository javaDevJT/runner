"""Account for every annotated declaration exactly once.

A declared field can participate in a converter without being an HTTP
property, and multiple attributes can describe the same property. Keep these
cases visible when reviewing the pinned inventory.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import re

import adjacent
import dto
from schema import Member
from upstream import require
import vss_payload

# Unprojected classes are named explicitly. A new owner needs a review even
# in an already known directory. The table separately fixes the source file
# and the number of declarations per role within that owner.
AUXILIARY = {
    "src/Runner.Common/": ("local", {"TraceSetting"}),
    "src/Runner.Sdk/": ("plugin-ignore", {"RunnerActionPluginExecutionContext"}),
    "src/Runner.Worker/": ("local", {
        "IssueMatchersConfig", "IssueMatcherConfig", "IssuePatternConfig", "SetupInfo",
        "RepositoryTrackingConfig", "TrackingConfig",
    }),
    "src/Sdk/Common/": ("instrumentation", {"VssTraceActivity", "PerformanceTimingGroup", "PerformanceTimingEntry"}),
    "src/Sdk/DTLogging/": ("instrumentation", {"NewRegexSecretEventArgs", "NewVariableSecretEventArgs"}),
    "src/Sdk/Expressions/": ("expression", {
        "ArrayExpressionData", "BooleanExpressionData", "CaseSensitiveDictionaryExpressionData",
        "CaseSensitiveDictionaryExpressionData.DictionaryExpressionDataPair", "DictionaryExpressionData",
        "DictionaryExpressionData.DictionaryExpressionDataPair", "ExpressionData",
        "NumberExpressionData", "StringExpressionData",
    }),
    "src/Sdk/WebApi/": ("sdk-model", {
        "FileContainer", "JsonPatchOperation", "AttributeDescriptor", "AttributesContainer",
        "AttributesQueryContext", "Avatar", "ITimeStamped", "IVersioned", "Profile", "ProfileAttributeBase",
    }),
    "src/Sdk/WorkflowParser/": ("parser", {
        "ActionStep", "ActionsEnvironmentReference", "FileInfo", "GroupPermitSetting", "Job",
        "TemplateValidationError", "BasicExpressionToken", "BooleanToken", "ExpressionToken", "MappingToken",
        "NumberToken", "SequenceToken", "StringToken", "TemplateToken", "Permissions", "ReferencedWorkflow",
        "ReusableWorkflowJob", "RunStep", "RunsOn", "Snapshot", "Strategy", "StrategyConfiguration",
        "WorkflowFeatures", "WorkflowTemplate", "WorkflowValidationError",
    }),
}


def assign(roles: dict[str, str], source: str, role: str) -> None:
    require(source not in roles, f"{source}: overlapping roles {roles.get(source)} and {role}")
    roles[source] = role


def classify(members: list[Member]) -> dict[str, str]:
    declarations = {m.source: m for m in members}
    require(len(declarations) == len(members), "duplicate serialization declaration")
    models = {
        "fields": dto.select(members),
        "incoming": dto.incoming(members),
        **{p: vss_payload.select(p, members) for p in vss_payload.OWNERS},
        "nested_fields": adjacent.nested(members),
        "dap_fields": adjacent.debugger(members),
        "enum_values": adjacent.enums(members),
    }
    roles = {}
    for package, fields in models.items():
        for field in fields:
            assign(roles, field.source, package)
    for member in members:
        if member.source in roles:
            continue
        if member.source.startswith("src/Sdk/DTWebApi/WebApi/RunnerGroup.cs:"):
            require(member.owner == "RunnerGroup" and member.attribute == "DataMember" and
                    any(m.owner == member.owner and m.member == member.member and m.attribute == "JsonProperty"
                        and m.source.split(":")[0] == member.source.split(":")[0]
                        and roles.get(m.source) == "incoming" for m in members),
                    f"{member.source}: missing explicit runner group property")
            assign(roles, member.source, "overridden")
            continue
        for prefix, (role, owners) in AUXILIARY.items():
            if member.source.startswith(prefix) and member.owner in owners:
                if role == "plugin-ignore":
                    require(member.attribute == "JsonIgnore", "review serialization across the plugin boundary")
                assign(roles, member.source, role)
                break
        require(member.source in roles, f"{member.source}: unclassified declaration {member.owner}.{member.member}")
    require(roles.keys() == declarations.keys(), "member scope differs from the pinned declarations")
    check_references(members, roles, set(models))
    return roles


def check_references(members: list[Member], roles: dict[str, str], models: set[str]) -> None:
    """Catch modeled fields referring to declared types left entirely outside the models.

    Check identifiers inside lists, dictionaries and nullable types as well as
    bare types. Some local parser names also occur in the transport libraries.
    This is a check of unambiguous omissions, not C# namespace resolution.
    """
    modeled = {m.owner.rsplit(".", 1)[-1] for m in members if roles[m.source] in models}
    excluded = {m.owner.rsplit(".", 1)[-1] for m in members} - modeled
    for m in members:
        if roles[m.source] in models and m.attribute in {"DataMember", "JsonProperty"}:
            unmodeled = excluded.intersection(re.findall(r"[A-Za-z_]\w*", m.kind))
            require(not unmodeled, f"{m.source}: unmodeled nested declarations {sorted(unmodeled)}")


def table(members: list[Member]) -> str:
    roles = classify(members)
    counts = Counter((m.source.split(":")[0], m.owner, roles[m.source]) for m in members)
    return "source\towner\trole\tdeclarations\n" + "".join(
        f"{path}\t{owner}\t{role}\t{count}\n" for (path, owner, role), count in sorted(counts.items())
    )


def check(path: Path, members: list[Member]) -> None:
    require(path.read_text() == table(members), "review the classification of serialization declarations")
