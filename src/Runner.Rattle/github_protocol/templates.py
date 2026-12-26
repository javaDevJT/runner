"""Check the template types reachable through the Linux worker's two evaluators.

The compiler checks the Rattle functions against the AnTT equations. This
module checks those equations against the method dispatch in C# and the
embedded resources. Only worker roots enter the traversal. Unrelated
server-side workflow parsing must not expand the claims of this model.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import json
from pathlib import Path
import re

from upstream import require

WORKER = "src/Runner.Worker/"
PIPELINE = "src/Sdk/DTPipelines/Pipelines/ObjectTemplating/"
WORKFLOW = "src/Sdk/WorkflowParser/"
LEGACY = "src/Sdk/DTObjectTemplating/ObjectTemplating/"
SCHEMAS = {
    "Act": WORKER + "action_yaml.json",
    "Pipeline": "src/Sdk/DTPipelines/workflow-v1.0.json",
    "Workflow": WORKFLOW + "workflow-v1.0.json",
}
CONSTANTS = {
    "PipelineTemplateConstants": PIPELINE + "PipelineTemplateConstants.cs",
    "TemplateConstants": LEGACY + "TemplateConstants.cs",
    "WorkflowTemplateConstants": WORKFLOW + "Conversion/WorkflowTemplateConstants.cs",
}
CORE = ("null", "boolean", "number", "string", "sequence", "mapping")
FORMS = (*CORE, "one-of")


def symbol(name: str) -> str:
    require(re.fullmatch(r"[a-z][a-zA-Z0-9]*(?:-[a-z0-9]+)*", name), f"unexpected template name {name}")
    return "".join(part[0].upper() + part[1:] for part in name.split("-"))


def rule(group: str, name: str) -> str:
    return ("Core" if name in (*CORE, "any") else group) + symbol(name)


def methods(lines: list[str]) -> dict[str, str]:
    # The action manager also declares an interface in the same file.
    # Restrict matches to methods with a body at declaration indentation.
    entries = {}
    for method in re.finditer(
            r"^        public [\w.<>, ]+ (Load|Evaluate\w+)\([^;{}]*\)\s*\n        \{\n(.*?)^        \}",
            "\n".join(lines), re.M | re.S):
        require(method[1] not in entries, f"unexpected overload of {method[1]}")
        entries[method[1]] = method[2]
    return entries


def entry(source, body: str, read: bool) -> str:
    call = "TemplateReader.Read" if read else "TemplateEvaluator.Evaluate"
    refs = re.findall(re.escape(call) + r"\(\w+,\s*([^,]+),", body)
    require(len(refs) == 1, f"expected one template root for {call}, got {refs}")
    if match := re.fullmatch(r'"([a-z-]+)"', refs[0]):
        return match[1]
    name = refs[0].split(".")
    require(len(name) == 2 and name[0] in CONSTANTS and name[1].isidentifier(),
            f"unknown template reference {refs[0]}")
    names = re.findall(rf'\bconst String {name[1]} = "([a-z-]+)";', "\n".join(source[CONSTANTS[name[0]]]))
    require(len(names) == 1, f"unknown template root {refs[0]}")
    return names[0]


@dataclass(frozen=True)
class Root:
    label: str
    legacy: str
    shadow: str
    method: str
    action: bool


def roots(source) -> list[Root]:
    result = []
    for action, wrapper, first, second, suffix, count in (
        (False, "PipelineTemplateEvaluatorWrapper", PIPELINE + "PipelineTemplateEvaluator.cs",
         WORKFLOW + "WorkflowTemplateEvaluator.cs", "Evaluator", 12),
        (True, "ActionManifestManagerWrapper", WORKER + "ActionManifestManagerLegacy.cs",
         WORKER + "ActionManifestManager.cs", "Manager", 5),
    ):
        lines = source[WORKER + wrapper + ".cs"]
        calls = methods(lines)
        old, new = methods(source[first]), methods(source[second])
        require(len(calls) == count == sum(line.count("return EvaluateAndCompare(") for line in lines)
                and calls.keys() == old.keys(), f"{wrapper}: review worker methods")
        for name, body in calls.items():
            labels = re.findall(r'(?m)^ +"(\w+)",$', body)
            legacy = re.findall(rf"_legacy{suffix}\.(\w+)\(", body)
            shadow = re.findall(rf"_new{suffix}\.(\w+)\(", body)
            require(labels == legacy == [name] and len(shadow) == 1 and shadow[0] in new,
                    f"{wrapper}: review dispatch for {name}")
            a = entry(source, old[name], name == "Load")
            b = entry(source, new[shadow[0]], name == "Load")
            require(a == b, f"{wrapper}: different roots for {name}")
            result.append(Root(name, rule("Act" if action else "Pipeline", a),
                               rule("Act" if action else "Workflow", b), shadow[0], action))
    require(len({r.label for r in result}) == len(result), "ambiguous template method")
    return result


def builtins(source) -> dict[str, dict]:
    """The two SDK classes define the same primitive and recursive types."""
    for base in (LEGACY, WORKFLOW + "ObjectTemplating/"):
        text = "\n".join(source[base + "Schema/TemplateSchema.cs"]).split("foreach (var pair in mapping)", 1)[0]
        declared = re.findall(r"Definitions\.Add\(TemplateConstants\.(\w+), (\w+)Definition\);", text)
        arms = re.findall(r"anyDefinition\.OneOf\.Add\(TemplateConstants\.(\w+)\);", text)
        require(declared == [(symbol(k), k) for k in (*CORE, "any")] and arms == list(map(symbol, CORE))
                and "new SequenceDefinition { ItemType = TemplateConstants.Any }" in text
                and "new MappingDefinition { LooseKeyType = TemplateConstants.String, "
                    "LooseValueType = TemplateConstants.Any }" in text,
                f"{base}: review built-in template definitions")
    return {
        **{k: {k: {}} for k in CORE[:4]},
        "sequence": {"sequence": {"item-type": "any"}},
        "mapping": {"mapping": {"loose-key-type": "string", "loose-value-type": "any"}},
        "any": {"one-of": list(CORE)},
    }


@dataclass(frozen=True)
class Node:
    name: str
    shape: str
    nonempty: bool
    expression: bool
    item: str | None
    loose: tuple[str, str] | None
    alternatives: tuple[str, ...]
    fields: tuple[tuple[str, str, bool], ...]
    context: tuple[str, ...]


def project(group: str, name: str, obj: dict) -> Node:
    kinds = set(obj).intersection(FORMS)
    require(len(kinds) == 1 and set(obj) - kinds <= {"context", "description"},
            f"{name}: unknown template definition")
    kind = next(iter(kinds))
    text = obj.get("string", {})
    sequence = obj.get("sequence", {})
    mapping = obj.get("mapping", {})
    arms = obj.get("one-of", [])
    require(set(text) <= {"require-non-empty", "is-expression"}
            and all(isinstance(value, bool) for value in text.values())
            and (kind != "sequence" or set(sequence) == {"item-type"})
            and set(mapping) <= {"properties", "loose-key-type", "loose-value-type"}
            and ("loose-key-type" in mapping) == ("loose-value-type" in mapping)
            and (kind != "one-of" or (isinstance(arms, list) and arms))
            and (kind not in CORE[:3] or not obj[kind]), f"{name}: unsupported template constraints")
    loose = None
    if "loose-key-type" in mapping:
        loose = (rule(group, mapping["loose-key-type"]), rule(group, mapping["loose-value-type"]))
    fields = []
    for key, prop in mapping.get("properties", {}).items():
        if isinstance(prop, str):
            prop = {"type": prop}
        required = prop.get("required", False)
        require(set(prop) <= {"type", "description", "required"} and isinstance(required, bool),
                f"{name}.{key}: unsupported template property")
        fields.append((key, rule(group, prop["type"]), required))
    return Node(rule(group, name), "Form" + symbol(kind), text.get("require-non-empty", False),
                text.get("is-expression", False), rule(group, sequence["item-type"]) if sequence else None,
                loose, tuple(rule(group, arm) for arm in arms), tuple(fields), tuple(obj.get("context", [])))


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate template schema member")
    return result


def reachable(source, entries: list[Root]) -> dict[str, Node]:
    # Keep core types shared. A reference to 'string' in the action schema
    # and another in the legacy pipeline have identical primitive semantics.
    nodes = {}
    for group, definitions in [
        ("Core", builtins(source)),
        *((g, json.loads("\n".join(source[path]), object_pairs_hook=unique)["definitions"])
          for g, path in SCHEMAS.items()),
    ]:
        for name, raw in definitions.items():
            key = rule(group, name)
            require(key not in nodes, f"duplicate template type {key}")
            nodes[key] = (group, name, raw)

    seen = {}
    pending = deque(key for r in entries for key in (r.legacy, r.shadow))
    while pending:
        key = pending.popleft()
        if key in seen:
            continue
        require(key in nodes, f"missing template definition {key}")
        node = project(*nodes[key])
        seen[key] = node
        if node.item:
            pending.append(node.item)
        if node.loose:
            pending.extend(node.loose)
        pending.extend(node.alternatives)
        pending.extend(target for _, target, _ in node.fields)
    return dict(sorted(seen.items()))


def requirement(text: str) -> str:
    return "Need" + symbol(text.partition("(")[0])


def dependencies(nodes: dict[str, Node]) -> dict[str, str]:
    result = {}
    for node in nodes.values():
        for name in node.context:
            key = requirement(name)
            require(result.setdefault(key, name) == name
                    and re.fullmatch(r"\w+(\([0-9]+,[0-9]+\))?", name), f"review context {name}")
    return dict(sorted(result.items()))


def octets(text: str) -> str:
    return "[ " + ", ".join(map(str, text.encode("ascii"))) + " ]"


def equations(path: Path, expected: dict[str, dict[str, str]]) -> None:
    """Check closed, single-line AnTT tables in order, including defaults."""
    text = path.read_text()
    for function, table in expected.items():
        rows = [f"{function} {name} = {value}" for name, value in table.items()]
        actual = [line for line in text.splitlines() if line.startswith(function + " ")]
        if actual != rows:
            difference = next((name for name, row, other in zip(table, rows, actual)
                               if row != other), "row count")
            raise ValueError(f"{path}: check {function} against worker template sources at {difference}")


def check_bindings(directory: Path, source, contexts: dict[str, str]) -> None:
    """Every required workflow key has a compatibility binding.

    The newer evaluator has one extra value name outside the reachable
    declarations. Shadow conversion of a real function is case sensitive.
    """
    values = {name for name in contexts.values() if "(" not in name}
    functions = {name.partition("(")[0]: key for key, name in contexts.items() if "(" in name}
    for file, cls, extra in (
        (PIPELINE + "PipelineTemplateEvaluator.cs", "PipelineTemplateConstants", set()),
        (WORKFLOW + "WorkflowTemplateEvaluator.cs", "WorkflowTemplateConstants", {"jobs"}),
    ):
        text = "\n".join(source[file])
        constants = dict(re.findall(r'\bconst String (\w+) = "([^"]+)";', "\n".join(source[CONSTANTS[cls]])))
        for kind, expected in (("Value", values | extra), ("Function", set(functions))):
            block = re.findall(rf"s_expression{kind}Names = new\[\]\s*{{([^}}]+)}};", text)
            require(len(block) == 1, f"{file}: expected one set of {kind} bindings")
            names = re.findall(rf"{cls}\.(\w+),", block[0])
            require(len(names) == len(expected) and {constants.get(n) for n in names} == expected,
                    f"{file}: incomplete {kind} bindings")
    for file in ("PipelineTemplateEvaluatorWrapper.cs", "ActionManifestManager.cs"):
        text = "\n".join(source[WORKER + file])
        arms = re.findall(r'"(\w+)" => new GitHub\.Actions\.Expressions\.FunctionInfo<Expressions\.'
                          r'New(\w+)Function>\(func\.Name, func\.MinParameters, func\.MaxParameters\),', text)
        require(len(arms) == len(functions) and dict(arms) == {k: symbol(k) for k in functions},
                f"{file}: review comparison function dispatch")
    spec = (directory / "template_scope/specs/Lib.antt").read_text()
    tests = [f"cond (text_eq raw {octets(name)}) (Some {key})" for name, key in functions.items()]
    expected = " (".join(tests) + " None" + ")" * (len(tests) - 1)
    body = spec.partition("\nconvert raw =")[2].partition("\n\n")[0]
    require(" ".join(body.split()) == expected, "review exact template function names")


def check(directory: Path, source) -> tuple[int, int, int, int]:
    routes = roots(source)
    nodes = reachable(source, routes)
    contexts = dependencies(nodes)
    check_bindings(directory, source, contexts)
    fields = {
        "Field" + n.name + symbol(name): f"({n.name}, {octets(name)}, {target}, {str(required).lower()})"
        for n in nodes.values() for name, target, required in n.fields
    }
    counts = len(routes), len(nodes), len(fields), sum(len(n.context) for n in nodes.values())
    require(counts == (17, 79, 83, 339) and len(contexts) == 16
            and len(fields) == sum(len(n.fields) for n in nodes.values()),
            f"review template roots, definitions, fields or contexts {counts}")

    equations(directory / "template_methods/specs/Lib.antt", {
        "roots": {r.label: f"({'Action' if r.action else 'Workflow'}, {r.legacy}, {r.shadow})" for r in routes},
        "names": {r.label: f"({octets(r.label)}, {octets(r.method)})" for r in routes},
    })
    equations(directory / "template_nodes/specs/Lib.antt", {
        "shape": {k: f"({v.shape}, {str(v.nonempty).lower()}, {str(v.expression).lower()})"
                  for k, v in nodes.items()},
        "item": {k: "Some " + v.item for k, v in nodes.items() if v.item} | {"_": "None"},
        "loose": {k: f"Some ({', '.join(v.loose)})" for k, v in nodes.items() if v.loose} | {"_": "None"},
        "alternatives": {k: f"[ {', '.join(v.alternatives)} ]" for k, v in nodes.items()
                         if v.alternatives} | {"_": "[]"},
    })
    equations(directory / "template_fields/specs/Lib.antt", {"member": fields})
    owners = {
        k: "[ " + ", ".join("Field" + k + symbol(name) for name, _, _ in v.fields) + " ]"
        for k, v in nodes.items() if v.fields
    }
    equations(directory / "template_properties/specs/Lib.antt", {"fields": owners | {"_": "[]"}})
    equations(directory / "template_requirements/specs/Lib.antt", {
        "declared": {k: "[ " + ", ".join(map(requirement, v.context)) + " ]"
                     for k, v in nodes.items() if v.context} | {"_": "[]"},
        "reader": {k: octets(v) for k, v in contexts.items()},
        "evaluator": {k: octets(v.split("(")[0] + "()" if "(" in v else v) for k, v in contexts.items()},
        "callable": {k: "true" for k, v in contexts.items() if "(" in v} | {"_": "false"},
    })
    return counts
