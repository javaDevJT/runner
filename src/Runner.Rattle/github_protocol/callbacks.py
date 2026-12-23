"""Link pinned converter registrations and serializer callbacks to reviewed contracts."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import math
from pathlib import Path
import re
import struct

from upstream import require, source_range

HEADER = "source\tmechanism\thandler\tscope\tpolicy\tobligation"
PARSERS = ("src/Sdk/Expressions/", "src/Sdk/WorkflowParser/")
SDK_UTILITIES = (
    "src/Sdk/WebApi/WebApi/Contracts/Identity/IdentityDescriptor.cs",
    "src/Sdk/WebApi/WebApi/Contracts/Patch/PatchOperation.cs",
    "src/Sdk/PipelinesWebApi/Contracts/GetArtifactExpandOptions.cs",
)
PLUGIN = "src/Runner.Worker/Container/ContainerHooks/HookInput.cs"
VALIDATION = "src/Sdk/Common/Common/Utility/PropertyValidation.cs"
ATTRIBUTE = re.compile(r"^\s*\[(OnSerializing|OnSerialized|OnDeserializing|OnDeserialized|"
                       r"JsonConverter|TypeConverter|JsonDictionary)\b")


@dataclass(frozen=True)
class Site:
    reference: str
    mechanism: str
    handler: str


def scope(path: str) -> str:
    if path.startswith(PARSERS):
        return "local-parser"
    if path == PLUGIN:
        return "local-plugin"
    if path in SDK_UTILITIES:
        return "sdk-utility"
    return "contract"


def detect(source: dict[str, list[str]]) -> list[Site]:
    """Scan the attribute and registration forms at the pin, ignoring commented attributes."""
    result = []
    for path, lines in sorted(source.items()):
        if not path.endswith(".cs"):
            continue
        for i, line in enumerate(lines, 1):
            attribute = ATTRIBUTE.match(line)
            if not attribute and "Converters.Add" not in line:
                continue
            ref = f"{path}:{i}-{i}"
            if attribute:
                mechanism = attribute[1]
                if mechanism.startswith("On"):
                    declaration = next((text.strip() for text in lines[i:] if text.strip()), "")
                    require(declaration == f"private void {mechanism}(StreamingContext context)",
                            f"{ref}: unexpected callback declaration")
                    handler = mechanism
                else:
                    if mechanism == "JsonDictionary" and line.strip() == "[JsonDictionary]":
                        continue
                    match = re.fullmatch(r"\s*\[\w+\((?:ItemConverterType\s*=\s*)?"
                                         r"typeof\((\w+(?:<\w+>)?)\)\)\]\s*", line)
                    require(match, f"{ref}: unexpected converter attribute")
                    handler = match[1]
            else:
                if line.lstrip().startswith("//"):
                    continue
                match = re.search(r"\bConverters\.Add\(new (\w+)\b", line)
                require(match, f"{ref}: unexpected converter registration")
                mechanism, handler = "Registered", match[1]
            result.append(Site(ref, mechanism, handler))
    return result


def check(path: Path, definitions: dict, source: dict[str, list[str]] | None) -> tuple[int, int]:
    lines = path.read_text().splitlines()
    require(lines and lines[0] == HEADER, f"{path}: invalid callback header")
    sites, mapped = [], 0
    policies = {}
    for number, line in enumerate(lines[1:], 2):
        label = f"{path}:{number}"
        row = line.split("\t")
        require(len(row) == 6 and len(row[-1].strip()) >= 12, f"{label}: missing callback classification")
        ref, mechanism, handler, role, policy, _ = row
        owner, start, end = source_range(ref, source)
        require(start == end and role == scope(owner), f"{label}: wrong callback scope or range")
        sites.append(Site(ref, mechanism, handler))
        if role == "local-parser":
            require(policy == "-", f"{label}: local parser cannot count as a protocol contract")
            continue
        package, _, function = policy.partition(".")
        require(function in definitions.get(package, {}), f"{label}: unknown callback policy {policy}")
        if package not in policies:
            table = path.parent / package / "sources.tsv"
            policies[package] = {name: anchors.split(",") for name, anchors, _ in
                                 (record.split("\t") for record in table.read_text().splitlines())}
        refs = policies[package].get(function, [])
        require(any(file == owner and a <= start <= b for file, a, b in
                    (source_range(r, source) for r in refs)), f"{label}: {policy} lacks the callback anchor")
        mapped += 1
    require(mapped and len({s.reference for s in sites}) == len(sites), f"{path}: missing or duplicate site")
    if source is not None:
        expected = detect(source)
        require(sites == expected, f"{path}: converter or callback inventory differs from pinned source")
    return len(sites), mapped


def property_names(path: Path, source: dict[str, list[str]] | None) -> int:
    """Compare both directions of the typed property map to the SDK allowlist."""
    text = path.read_text()
    canonical = re.findall(r"(?m)^canonical (\w+) = \[ ([0-9]+(?:, [0-9]+)*) \]$", text)
    names = [(kind, bytes(map(int, units.split(", "))).decode("ascii")) for kind, units in canonical]
    require(len(names) == len(set(dict(names))) == len({n.lower() for _, n in names}) == 17,
            f"{path}: missing or duplicate property type")
    for kind, name in names:
        require(name.startswith("System.") and kind == "P" + name[7:].replace("[]", "Array"),
                f"{path}: invalid nominal property type {name}")
    terms = [f"cond (text_eq n [ {', '.join(str(ord(c)) for c in name.lower())} ]) (Some {kind})"
             for kind, name in names]
    expected = "let n = in_lowercase s in " + " (".join(terms) + " None" + ")" * (len(terms) - 1)
    body = re.search(r"(?m)^identify s =\n((?:[ \t]+[^\n]+\n)+)", text)
    require(body and " ".join(body[1].split()) == expected, f"{path}: property lookup differs from type names")
    if source is not None:
        lines = "\n".join(source[VALIDATION])
        decl = re.search(r"s_validPropertyTypeStrings = new Dictionary<String, Type>"
                         r"\(StringComparer.OrdinalIgnoreCase\)\s*\{(.*?)\n\s*\};", lines, re.S)
        require(decl, f"{VALIDATION}: missing case-insensitive property dictionary")
        entries = re.findall(r'\{\s*"([^"]+)",\s*typeof\(([\w\[\]]+)\)\s*\}', decl[1])
        require(len(entries) == decl[1].count("{") and
                sorted(entries) == sorted((name, name[7:]) for _, name in names),
                f"{VALIDATION}: property allowlist differs from contract")
    return len(names)


def property_limits(path: Path, source: dict[str, list[str]]) -> None:
    """Translate the C# expressions to the units used by the AnTT contracts."""
    declarations = "\n".join(source[VALIDATION])

    def extract(pattern: str) -> tuple[str, ...]:
        matches = list(re.finditer(pattern, declarations))
        require(len(matches) == 1, f"{VALIDATION}: expected one declaration for {pattern}")
        return matches[0].groups()

    def bound(name: str) -> int:
        value, = extract(rf"const Int32 c_{name} = (\d+(?: \* \d+)*);")
        return math.prod(map(int, value.split(" * ")))

    def bits(name: str) -> int:
        literal, = extract(rf'Double s_{name} = Double\.Parse\("(-?\d+\.\d+E[+-]\d+)", '
                           r'CultureInfo\.InvariantCulture\);')
        return int.from_bytes(struct.pack(">d", float(literal)), "big")

    lo, hi = bits("minPositive"), bits("maxPositive")
    sign = 1 << 63
    require(0 < lo <= hi < (0x7FF << 52) and
            bits("minNegative") == sign + hi and bits("maxNegative") == sign + lo,
            f"{VALIDATION}: Double range is not symmetric about zero")

    start = extract(r"DateTime s_minAllowedDateTime = new DateTime\((\d+), (\d+), (\d+), "
                    r"0, 0, 0, DateTimeKind\.Utc\);")
    days, = extract(r"DateTime s_maxAllowedDateTime = DateTime\.SpecifyKind\(DateTime\.MaxValue, "
                    r"DateTimeKind\.Utc\)\.AddDays\((-\d+)\);")
    ticks_per_day = 86400 * 10**7
    minimum = (date(*map(int, start)).toordinal() - 1) * ticks_per_day
    maximum = date.max.toordinal() * ticks_per_day - 1
    stop = maximum + int(days) * ticks_per_day + 1
    expected = {
        "name chars first last": f"ltb 0 (length chars) && leb (length chars) {bound('maxPropertyNameLengthInChars')} "
                                 "&& characters chars && not (first || last)",
        "spelling units ok": f"ok && leb units {bound('maxStringValueLength')}",
        "binary bytes": f"leb bytes {bound('maxByteValueSize')}",
        "date ticks specified utc": f"eqb ticks 0 || eqb ticks {maximum} || "
                                    f"(specified && leb {minimum} utc && ltb utc {stop})",
        "magnitude bits": f"cond (ltb bits {sign}) bits (bits - {sign})",
        "real bits": f"let n = magnitude bits in eqb n 0 || (leb {lo} n && leb n {hi})",
    }
    text = path.read_text()
    for signature, body in expected.items():
        matches = re.findall(rf"(?m)^{signature} =([^\n]*(?:\n[ \t]+[^\n]+)*)", text)
        require(len(matches) == 1 and " ".join(matches[0].split()) == body,
                f"{path}: {signature} differs from PropertyValidation bounds")
