"""Index serialization declarations in the pinned tree without running the SDK.

This is a scanner for this source revision. It deliberately records declared
names and formatter hints separately. Custom converters and runtime dictionaries
can change the wire representation. A whole-source digest guards the scanner's
closed set of inputs.
"""

from __future__ import annotations

from dataclasses import astuple, dataclass
from pathlib import Path
import re

from upstream import require, source_range

MEMBER = re.compile(r"^\s*\[(DataMember|JsonProperty|EnumMember|JsonIgnore|IgnoreDataMember)\b([^\]]*)\]")
TYPE = re.compile(
    r"^( *)(?:(?:public|private|internal|protected|sealed|static|partial|abstract|readonly|new)\s+)*"
    r"(class|struct|enum|interface)\s+(\w+)"
)
FIELD = re.compile(
    r"(?:(?:public|private|internal|protected|abstract|virtual|static|new|readonly|override|sealed)\s+)*"
    r"([\w.?:<>\[\], ]+?)\s+(\w+)\s*(?:$|[{;=]|//)"
)
ENUM = re.compile(r"(\w+)(?:\s*=\s*([^,]+))?,?\s*(?://.*)?$")
CONSTANT = re.compile(r'\bconst (?:String|string)\s+(\w+)\s*=\s*"([^"]+)"')
TYPE_OPTIONS = re.compile(r"^\s*\[(JsonObject|JsonConverter|DataContract|CollectionDataContract)\b([^\]]*)\]")
OPTS = re.compile(r'\b(Name|Order|IsRequired|EmitDefaultValue|NullValueHandling|Value)\s*=\s*'
                  r'("[^"]*"|nameof\(\w+\)|[\w.]+)')
HEADER = "source\towner\tattribute\tmember\ttype_or_enum_value\tdeclared_name\tsettings\tformatter_hint"


@dataclass(frozen=True)
class Member:
    source: str
    owner: str
    attribute: str
    member: str
    kind: str
    name: str
    settings: str
    style: str


def property_name(value: str, constants: dict[str, str], label: str) -> str:
    if value.startswith('"') and value.endswith('"'):
        return value[1:-1]
    if value.startswith("nameof(") and value.endswith(")"):
        return value[7:-1]
    require(value in constants, f"{label}: unknown name constant {value}")
    return constants[value]


def attributes(tag: str, arguments: str, constants: dict[str, str], name: str, label: str):
    if tag == "EnumMember":
        # A second XML-only attribute shares the same brackets in IdentityEnumerations.
        arguments = re.sub(r',\s*XmlEnum\("\d+"\)$', "", arguments)
    options = dict(OPTS.findall(arguments))
    if tag == "JsonProperty":
        match = re.match(r'\("([^"]+)"', arguments)
        require(match, f"{label}: unexpected JsonProperty arguments {arguments}")
        name = match[1]
        arguments = arguments[match.end():]
    for key in ["Name", "Value"]:
        if key in options:
            name = property_name(options.pop(key), constants, label)
    require(not OPTS.sub("", arguments).strip("( )\t,"), f"{label}: unknown option {arguments}")
    if tag in {"IgnoreDataMember", "JsonIgnore"}:
        name = "-"
    return name, ",".join(f"{key}={value}" for key, value in sorted(options.items())) or "-"


def declaration(lines: list[str], index: int, after: str):
    while not after or after.startswith(("//", "[", "#")):
        index += 1
        require(index < len(lines), "unterminated serialization declaration")
        after = lines[index].strip()
    return index, after


def extract(source: dict[str, list[str]]) -> list[Member]:
    rows = []
    for path, lines in sorted(source.items()):
        if not path.endswith(".cs"):
            continue
        owners = []
        hint = "formatter"
        constants = dict(CONSTANT.findall("\n".join(lines)))
        for i, raw in enumerate(lines):
            line = raw.expandtabs(4)
            if line.lstrip().startswith("}"):
                while owners and owners[-1][0] >= len(line) - len(line.lstrip()):
                    owners.pop()
            option = TYPE_OPTIONS.match(line)
            if option and "SnakeCaseNamingStrategy" in option[2]:
                hint = "snake_case"
            owner = TYPE.match(line)
            if owner:
                indent = len(owner[1])
                while owners and owners[-1][0] >= indent:
                    owners.pop()
                owners.append((indent, owner[2], owner[3], hint))
                hint = "formatter"
            match = MEMBER.match(line)
            if not match:
                continue
            label = f"{path}:{i + 1}"
            require(owners, f"{label}: missing enclosing type")
            j, decl = declaration(lines, i, line[match.end():].strip())
            tag, args = match.groups()
            if owners[-1][1] == "enum":
                entry = ENUM.match(decl)
                require(entry, f"{label}: unsupported enum case {decl}")
                member, value = entry.groups()
                kind = (value or "implicit").split("//")[0].strip()
            else:
                field = FIELD.match(decl)
                require(field, f"{label}: unsupported declaration {decl}")
                kind, member = field.groups()
                require(kind not in {"public", "private", "protected", "internal"}, f"{label}: missing type")
            name, settings = attributes(tag, args, constants, member, label)
            # DefaultValue may precede or follow DataMember. Preserve the
            # declared default that EmitDefaultValue=false tests against.
            start = i
            while start > 0 and lines[start - 1].lstrip().startswith("["):
                start -= 1
            defaults = re.findall(r"\[DefaultValue\(([^)]*)\)\]", "\n".join(lines[start:j]))
            if defaults:
                require(len(defaults) == 1, f"{label}: multiple declared defaults")
                settings = ("" if settings == "-" else settings + ",") + "DefaultValue=" + defaults[0]
            rows.append(Member(f"{label}-{j + 1}", ".".join(item[2] for item in owners), tag,
                               member, kind, name, settings, owners[-1][3]))
    return rows


def table(rows: list[Member]) -> str:
    return HEADER + "\n" + "".join("\t".join(astuple(row)) + "\n" for row in rows)


def check(path: Path, source: dict[str, list[str]] | None) -> list[Member]:
    baseline = path.read_text(encoding="utf-8")
    lines = baseline.splitlines()
    require(lines and lines[0] == HEADER, "serialization inventory header changed")
    rows = []
    for number, line in enumerate(lines[1:], 2):
        fields = line.split("\t")
        require(len(fields) == 8 and all(fields), f"{path}:{number}: incomplete serialization declaration")
        row = Member(*fields)
        source_range(row.source, source)
        rows.append(row)
    require(len(rows) == len({row.source for row in rows}), "duplicate serialization declaration")
    if source is not None:
        require(baseline == table(extract(source)), "serialization declarations differ from pinned source")
    return rows
