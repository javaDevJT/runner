"""Index concrete exception inputs to the pinned VSS deserializer.

Only SDK source is read. We do not load assemblies, invoke reflection or
create any exception. Public class layout, attributes and constructor
signatures in this revision have a bounded grammar. Reject unknown forms.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path
import re

from upstream import require, source_range

SDK = "src/Sdk/"
HTTP = SDK + "WebApi/WebApi/"
WRAPPED = HTTP + "WrappedException.cs"
CLIENTS = {HTTP + f"HttpClients/{name}HttpClient.cs": name for name in ("FileContainer", "Location")}
VSS = "GitHub.Services.Common.VssException"
CHECK = "GitHub.Services.Security.AccessCheckException"
VSS_KEY = "VssAccessCheckException"
ROOTS = {"System.Exception", "System.ApplicationException"}
CLASS = re.compile(r"    (?P<form>public(?: (?:partial|abstract|sealed))?) class "
                   r"(?P<name>\w+)\s*:\s*(?P<parent>[\w.]+).*")
ATTRIBUTE = re.compile(r'\[ExceptionMapping\("([^"]+)", "([^"]+)", "([^"]+)", "([^"]+)"\)\]')
DIRECT = re.compile(r's_translatedExceptions\.Add\("(\w+)", typeof\((\w+)\)\);')
BASE = re.compile(r'\{ "(\w+)", typeof\(Security\.(\w+)\) \}')
OWNER_HEADER = "source\tclass\tbase\tvss\tform\tconstructors\tproperties"
MAPPING_HEADER = "source\tdictionary\tkey\towner\toldName\tminimum\texclusiveMax"


@dataclass(frozen=True)
class Owner:
    source: str
    name: str
    parent: str
    vss: str
    form: str
    constructors: str
    properties: str


@dataclass(frozen=True)
class Mapping:
    source: str
    dictionary: str
    key: str
    owner: str
    alias: str = "-"
    minimum: str = "-"
    maximum: str = "-"


def constructors(short: str, body: str) -> str:
    """Retain overload visibility and parameter types, independent of invocation success."""
    prefix = r"(?m)^        (public|internal|private|protected(?: internal)?)\s+"
    signatures = re.findall(prefix + short + r"\s*\(([^)]*)\)", body)
    starts = re.findall(r"(?m)^ *\w+(?: \w+)?\s+" + short + r"\s*\(", body)
    require(signatures and len(starts) == len(signatures), f"unparsed {short} constructor")
    result = []
    for modifier, args in signatures:
        parameters = []
        for param in args.split(",") if args.strip() else []:
            match = re.fullmatch(r"\s*([\w.]+(?:<\w+>)?)\s+\w+\s*", param)
            require(match, f"unknown parameter in {short}: {param}")
            parameters.append(match[1])
        result.append(f"{modifier}({','.join(parameters)})")
    return " ".join(result)


def properties(body: list[str]) -> str:
    fields = []
    for i, line in enumerate(body):
        if "[DataMember" in line:
            field = re.fullmatch(r" *public (\w+) (\w+) \{ get; private set; \}", body[i + 1])
            require(field, f"unrecognized exception property after {line.strip()}")
            fields.append(f"{field[2]}:{field[1]}")
    return ",".join(fields) or "-"


def locate(short: str, namespace: str, names: set[str]) -> str:
    if "System." + short in ROOTS:
        return "System." + short
    local = f"{namespace}.{short}"
    if local in names:
        return local
    matches = [name for name in names if name.endswith("." + short)]
    require(len(matches) == 1, f"missing or ambiguous SDK class {short}")
    return matches[0]


def derived(name: str, inheritance: dict[str, str]) -> str:
    seen = set()
    while name not in ROOTS:
        require(name in inheritance and name not in seen, f"invalid exception inheritance at {name}")
        seen.add(name)
        name = inheritance[name]
    return "yes" if VSS in seen else "no"


def index(source: dict[str, list[str]]) -> tuple[list[Owner], list[Mapping]]:
    owners, mappings, keys = [], [], []
    for path, lines in sorted(source.items()):
        if not path.startswith(SDK):
            continue
        namespace = ""
        pending = None
        for i, line in enumerate(lines):
            if match := re.fullmatch(r"namespace\s+([\w.]+)\s*\{?\s*", line):
                namespace = match[1]
            here = f"{path}:{i + 1}-{i + 1}"
            if "[ExceptionMapping" in line:
                attr = ATTRIBUTE.fullmatch(line.strip())
                require(attr and pending is None, f"{here} expected one mapping")
                pending = (i, *attr.groups())
            if "s_translatedExceptions.Add" in line or path == WRAPPED and "typeof(Security." in line:
                scope = CLIENTS.get(path)
                pattern = DIRECT if scope else BASE
                match = pattern.fullmatch(line.strip())
                require(match and (scope or path == WRAPPED), f"{here} unknown translation")
                keys.append((here, scope or "Base", match[1], match[2]))
            if not re.search(r"\bclass\s+(?:\w*Exception\b|\w+\s*:\s*[\w.]*Exception\b)", line):
                continue
            if line.lstrip().startswith("//") or (
                    path == WRAPPED and line.strip() == "public class WrappedException : ISecuredObject"):
                continue
            decl = CLASS.fullmatch(line)
            require(decl and namespace, f"{here} unparsed exception class")
            short = decl["name"]
            name = f"{namespace}.{short}"
            end = next((j for j in range(i + 1, len(lines)) if lines[j].rstrip() == "    }"), None)
            require(end is not None, f"{here} unterminated exception class")
            body = lines[i:end + 1]
            owners.append(Owner(f"{path}:{i + 1}-{end + 1}", name, decl["parent"], "",
                                decl["form"], constructors(short, "\n".join(body)), properties(body)))
            if pending:
                start, minimum, maximum, key, alias = pending
                require(0 < i - start <= 7, f"{here} unbound attribute")
                mappings.append(Mapping(f"{path}:{start + 1}-{i + 1}", "Attribute", key,
                                        name, alias, minimum, maximum))
                pending = None
        require(pending is None, f"{path} mapping without owner")
    names = {row.name for row in owners}
    parents = {r.name: locate(r.parent, r.name.rpartition(".")[0], names) for r in owners}
    resolved = [replace(r, parent=parents[r.name], vss=derived(r.name, parents)) for r in owners]
    mappings.extend(Mapping(ref, client, key, locate(short, "", names)) for ref, client, key, short in keys)
    return resolved, mappings

# Stable row order of the production listener's small projection. The VSS
# hierarchy and client maps above include many more classes than it branches on.
DT = "GitHub.DistributedTask.WebApi."
WEB = "GitHub.Services.WebApi."
POLICY = (
    CHECK, DT + "AccessDeniedException", DT + "TaskAgentNotFoundException",
    DT + "TaskAgentPoolNotFoundException", DT + "TaskAgentSessionExpiredException",
    DT + "TaskAgentAccessTokenExpiredException", WEB + "RunnerNotFoundException",
    "GitHub.Services.Common.VssUnauthorizedException", WEB + "HostedRunnerDeprovisionedException",
    DT + "UnresolvableActionDownloadInfoException", DT + "NonRetryableActionDownloadInfoException",
)
TIES = {"TaskJsonNotFoundException", "TaskDefinitionExistsException", "TaskOrchestrationPlanNotFoundException"}
PROPERTIES = ("Descriptor:IdentityDescriptor,IdentityDisplayName:String,Token:String,"
              "RequestedPermissions:int,NamespaceId:Guid")


def table(rows: list[Owner] | list[Mapping]) -> str:
    header = OWNER_HEADER if isinstance(rows[0], Owner) else MAPPING_HEADER
    return header + "\n" + "".join("\t".join(vars(row).values()) + "\n" for row in rows)


def parameters(owner: Owner) -> list[str]:
    signatures = re.findall(r"(?:public|private|internal|protected(?: internal)?)\(([\w.,<>]*)\)",
                            owner.constructors)
    require(signatures and len(signatures) == owner.constructors.count("("),
            f"malformed constructor list for {owner.name}")
    return [re.sub(r"\bstring\b", "String", item) for item in signatures]


def verify(owners: list[Owner], mappings: list[Mapping], source: dict[str, list[str]] | None) -> None:
    classes = {r.name: r for r in owners}
    inheritance = {r.name: r.parent for r in owners}
    require(len(classes) == len(owners) == 223 and set(POLICY) <= classes.keys(), "SDK class coverage changed")
    require(len({name.lower() for name in classes}) == len(classes), "case-folded class collision")
    for row in owners:
        source_range(row.source, source)
        require(row.vss == derived(row.name, inheritance), f"{row.name} has wrong VSS ancestry")
        require(row.properties == (PROPERTIES if row.name == CHECK else "-"), "unreviewed exception members")
        require(row.form in {"public", "public sealed", "public partial", "public abstract"},
                f"unreviewed class form for {row.name}")
    require(sum(len(parameters(r)) for r in owners) == 611, "SDK constructor count changed")
    require(sum(r.vss == "yes" for r in owners) == 213, "VSS class count changed")
    require(all("abstract" not in classes[n].form and "String,Exception" in parameters(classes[n])
                for n in POLICY[1:]), "listener exception no longer has its message and inner constructor")
    require("String,Exception" not in parameters(classes[CHECK]) and "String" in parameters(classes[CHECK]),
            "access-check constructor fallback changed")
    counts = Counter(r.dictionary for r in mappings)
    require(counts == {"Attribute": 128, "Base": 1, "FileContainer": 12, "Location": 6},
            "unexpected exception map coverage")
    seen = set()
    for entry in mappings:
        source_range(entry.source, source)
        require(entry.owner in classes, f"unknown exception owner {entry.owner}")
        require(entry.key and entry.key.isascii() and entry.key.isidentifier(), "invalid exception key")
        if entry.dictionary == "Attribute":
            require(entry.alias.endswith(", Version=14.0.0.0, Culture=neutral, PublicKeyToken=b03f5f7f11d50a3a")
                    and (entry.minimum, entry.maximum) == ("0.0", "3.0"), "unexpected exception alias")
        else:
            require(entry.key not in seen and (entry.alias, entry.minimum, entry.maximum) == ("-", "-", "-"),
                    "overlapping client key or misplaced version")
            seen.add(entry.key)
            require((entry.key, entry.owner) == (VSS_KEY, CHECK) if entry.dictionary == "Base" else
                    entry.key == entry.owner.rpartition(".")[2], "unexpected client key projection")
    aliases = Counter(m.alias for m in mappings if m.dictionary == "Attribute")
    collisions = {name for name, count in aliases.items() if count > 1}
    require(len(aliases) == 125 and len(collisions) == 3 and
            {name.partition(",")[0].rpartition(".")[2] for name in collisions} == TIES,
            "review equal-version exception aliases explicitly")
    if source is not None:
        require(index(source) == (owners, mappings), "SDK exception declarations differ from the reviewed tables")


def octets(value: str) -> str:
    return "[ " + ", ".join(map(str, value.encode("ascii"))) + " ]"


def choice(cases: list[tuple[str, str]], fallback: str) -> str:
    clauses = "\n".join(f"    (cond ({guard}) {answer}" for guard, answer in cases)
    return clauses + f"\n    {fallback}" + ")" * len(cases)


def dictionaries(rows: list[Mapping]) -> str:
    """The CLR type names come from the declarations owning the dictionary entries."""
    parts = []
    for scope, method in (("Base", "base"), ("FileContainer", "container"), ("Location", "location")):
        cases = [(f"text_eq key {octets(r.key)}", f"(Some {octets(r.owner)})")
                 for r in rows if r.dictionary == scope]
        tail = "None" if scope == "Base" else "(base key)"
        parts.append(f"abbrev pub {method} : bytes → Option bytes\n{method} key =\n{choice(cases, tail)}")
    return "\n\n".join(parts)


def identity(owners: list[Owner], rows: list[Mapping]) -> str:
    """Only the listener's policy projection is numbered. Slots 7 and 9 are non-VSS at the pin."""
    classes = {r.name: r for r in owners}
    access = next(r.key for r in rows if r.dictionary == "Base")
    inputs, outputs, keep = [], [], []
    for i, name in enumerate(POLICY, 1):
        label = access if i == 1 else name.rpartition(".")[2]
        comparison = f"text_eq key {octets(access)}" if i == 1 else f"text_eq name {octets(name.lower())}"
        inputs.append((comparison, str(i)))
        outputs.append((f"eqb kind {i}", octets(label)))
        if classes[name].vss == "yes":
            keep.append(f"eqb kind {i}")
    return "\n\n".join((
        "abbrev pub identify : bytes → bytes → ℕ\nidentify key name =\n" + choice(inputs, "0"),
        "abbrev pub canonical : ℕ → bytes\ncanonical kind =\n" + choice(outputs, "[]"),
        "abbrev pub exposed : ℕ → ℕ\nexposed kind = cond (" + " || ".join(keep) + ") kind 0",
    ))


def reflection(owners: list[Owner]) -> tuple[str, str]:
    """Check exact signatures. Successful binding and invocation are host observations."""
    priority = {"WrappedException": "Wrapper", "String,Exception": "Pair", "String": "Text", "": "Empty"}
    classes = {r.name: r for r in owners}
    selection = {r.name: next((value for signature, value in priority.items()
                               if signature in parameters(r)), None) for r in owners}
    require(Counter(selection.values()) == {"Pair": 182, "Text": 16, "Empty": 13, None: 12}
            and sum("abstract" in r.form for r in owners) == 5, "review SDK reflection signatures")
    groups = {}
    for kind, name in enumerate(POLICY, 1):
        groups.setdefault(selection[name], []).append(f"eqb kind {kind}")
    cases = [(" || ".join(checks), f"(Some {kind})") for kind, checks in groups.items()]
    constructor = "abbrev pub listener : ℕ → Option Constructor\nlistener kind =\n" + choice(cases, "None")
    fields = [p.partition(":")[0] for p in classes[CHECK].properties.split(",")]
    variants = ["Descriptor", "Display", "Token", "Permissions", "Namespace"]
    require(len(fields) == len(variants), "review access-check fields")
    cases = [(f"text_eq name {octets(key)}", f"(Some {tag})") for key, tag in zip(fields, variants)]
    members = choice(cases, "None").replace("\n", "\n    ").lstrip()
    member = ("abbrev pub property : bytes → bytes → Option Property\nproperty owner name =\n"
              f"    cond (text_eq owner {octets(CHECK)})\n        ({members}) None")
    return constructor, member


def checked_fragment(path: Path, expected: str) -> None:
    text = path.read_text()
    require(text.count(expected + "\n") == 1, f"{path}: exception contract differs from the SDK")


def check(root: Path, source: dict[str, list[str]] | None) -> tuple[int, int]:
    directory = root / "exception_keys"
    classes = (directory / "classes.tsv").read_text()
    translations = (directory / "mappings.tsv").read_text()
    owners = [Owner(*line.split("\t")) for line in classes.splitlines()[1:]]
    mappings = [Mapping(*line.split("\t")) for line in translations.splitlines()[1:]]
    verify(owners, mappings, source)
    require(table(owners) == classes and table(mappings) == translations, "invalid exception tables")
    checked_fragment(directory / "specs/Lib.antt", dictionaries(mappings))
    checked_fragment(root / "exception_policy/specs/Lib.antt", identity(owners, mappings))
    for fragment in reflection(owners):
        checked_fragment(root / "exception_unwrap/specs/Lib.antt", fragment)
    return len(owners), len(mappings)
