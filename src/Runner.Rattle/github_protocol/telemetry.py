"""Audit job and step telemetry construction, publication and delivery in the pinned C#.

The patterns cover the initializer and list forms used by this revision.
The complete source digest still guards changes outside these expressions.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

from upstream import require, source_range


HEADER = "source\tlist\ttype\tpolicy\tobligation"
LISTS = {"JobTelemetry": "worker", "jobTelemetry": "diagnostic", "_jobTelemetries": "queue"}
TYPES = {"General", "ActionCommand", "ConnectivityCheck"}
NEW = re.compile(r"\bnew\s+JobTelemetry\b")
TYPE = re.compile(r"\bType\s*=\s*JobTelemetryType\.(\w+)\b")
APPEND = re.compile(r"\b(JobTelemetry|jobTelemetry|_jobTelemetries)\??\s*\.\s*"
                    r"(AddRange|Add|Remove\w*|Insert\w*|Clear)\s*\(")


@dataclass(frozen=True)
class Site:
    source: str
    target: str
    kind: str


def detect(source: dict[str, list[str]]) -> list[Site]:
    """Find direct appends and local-variable initializers followed by an append."""
    sites = []
    for path, lines in sorted(source.items()):
        if not path.endswith(".cs"):
            continue
        text = "\n".join(lines)
        constructors = [m.start() for m in NEW.finditer(text)]
        consumed = []
        for call in APPEND.finditer(text):
            row = text.count("\n", 0, call.start()) + 1
            label = f"{path}:{row}"
            end = text.find(";", call.end())
            require(end >= 0, f"{label}: unterminated telemetry append")
            arg = text[call.end():end].strip()
            first = row
            target = LISTS[call[1]]
            if call[2] == "AddRange":
                require(target == "worker" and arg == "jobQueueTelemetry)",
                        f"{label}: unexpected telemetry merge")
                target, kind = "merge", "Queue"
            else:
                require(call[2] == "Add", f"{label}: unexpected telemetry mutation")
                if NEW.match(arg):
                    start = text.index(arg, call.end(), end)
                else:
                    require(arg == "telemetry)" and len(consumed) < len(constructors),
                            f"{label}: unrecognized telemetry argument")
                    start = constructors[len(consumed)]
                    prefix = text[text.rfind("\n", 0, start) + 1:start]
                    require(start < call.start() and re.fullmatch(r"\s*var\s+telemetry\s*=\s*", prefix)
                            and text[start:call.start()].count(";") == 1,
                            f"{label}: unpaired telemetry local")
                    first = text.count("\n", 0, start) + 1
                consumed.append(start)
                init = text[start:end]
                tags = TYPE.findall(init)
                require(len(tags) == 1 and tags[0] in TYPES and len(re.findall(r"\bMessage\s*=", init)) == 1,
                        f"{label}: review telemetry initializer")
                kind = tags[0]
            last = text.count("\n", 0, end) + 1
            sites.append(Site(f"{path}:{first}-{last}", target, kind))
        require(constructors == consumed, f"{path}: unmatched telemetry construction")
    return sites


def check_anchor(label, ref, policy, root, definitions, contracts, source, subject="telemetry"):
    """Each reviewed use must be inside an anchor on the named proof function."""
    owner, first, last = source_range(ref, source)
    package, _, function = policy.partition(".")
    require(function in definitions.get(package, {}), f"{label}: unknown {subject} policy {policy}")
    if package not in contracts:
        table = root / package / "sources.tsv"
        contracts[package] = {name: ranges.split(",") for name, ranges, _ in
                              (record.split("\t") for record in table.read_text().splitlines())}
    anchors = contracts[package].get(function, [])
    require(any(file == owner and a <= first and last <= b for file, a, b in
                (source_range(r, source) for r in anchors)), f"{label}: {policy} lacks the {subject} anchor")


def check(path: Path, definitions: dict, source: dict[str, list[str]] | None) -> tuple[int, int]:
    lines = path.read_text().splitlines()
    require(lines and lines[0] == HEADER, f"{path}: invalid telemetry header")
    sites = []
    contracts = {}
    for number, line in enumerate(lines[1:], 2):
        label = f"{path}:{number}"
        row = line.split("\t")
        require(len(row) == 5 and len(row[-1].strip()) >= 12, f"{label}: missing telemetry classification")
        ref, target, kind, policy, _ = row
        require((target == "merge" and kind == "Queue")
                or (target in LISTS.values() and kind in TYPES), f"{label}: invalid telemetry target or type")
        check_anchor(label, ref, policy, path.parent, definitions, contracts, source)
        sites.append(Site(ref, target, kind))
    require(sites and len({s.source for s in sites}) == len(sites), f"{path}: missing or duplicate telemetry site")
    if source is not None:
        require(sites == detect(source), f"{path}: telemetry inventory differs from pinned source")
    merged = sum(s.target == "merge" for s in sites)
    return len(sites) - merged, merged


STEP_HEADER = "source\toperation\tmember\tpolicy\tobligation"
STEP = re.compile(r"\b(?:[Aa]ctionsSteps?Telemetry|Steps?Telemetry|_stepTelemetryPublished|"
                  r"PublishStepTelemetry|ErrorMessages)\b")
WRITE = re.compile(r"\bStepTelemetry\.(\w+)\s*=(?!=)")
COPY = re.compile(r"\b(\w+)\s*=\s*StepTelemetry\?\.(\w+)\s*,")
METADATA = {"Action": "ActionName", "Ref": "Ref", "Type": "Type"}


def step_use(line: str) -> tuple[str, str]:
    """Classify the simple C# forms at this pin. An unfamiliar access needs review."""
    if match := WRITE.search(line):
        return "set", match[1]
    if match := COPY.search(line):
        require(METADATA.get(match[2]) == match[1], "unexpected step result copy")
        return "copy", match[2]
    if "StepTelemetry.ErrorMessages.Add(" in line:
        return "append", "ErrorMessages"
    if "StepTelemetry.ErrorMessages.Count" in line:
        return "count", "ErrorMessages"
    if "StepTelemetry?.Type" in line:
        return "read", "Type"
    if "this.StepTelemetry = new ActionsStepTelemetry" in line:
        return "set", "IsEmbedded"
    if "this.ErrorMessages = new List<string>()" in line:
        return "initialize", "ErrorMessages"
    if "StepsTelemetry = new List<ActionsStepTelemetry>()" in line:
        return "initialize", "StepsTelemetry"
    if "StepsTelemetry.Add(StepTelemetry)" in line:
        return "append", "StepsTelemetry"
    if "new JobCompletedEvent(" in line and "Global.StepsTelemetry" in line:
        return "send", "StepsTelemetry"
    if "PublishStepTelemetry()" in line:
        return ("declare" if "void " in line else "invoke"), "PublishStepTelemetry"
    if "_stepTelemetryPublished" in line:
        return ("set" if "=" in line else "read"), "_stepTelemetryPublished"
    if "StringUtil.ConvertToJson(StepTelemetry)" in line:
        return "trace", "StepTelemetry"
    if re.search(r"\b[Aa]ctionsStepsTelemetry\b", line):
        return "event", "ActionsStepsTelemetry"
    if re.search(r"\bActionsStepTelemetry\b|public List<string> ErrorMessages", line):
        return "declare", "ActionsStepTelemetry"
    raise ValueError(f"unrecognized step telemetry access {line!r}")


def detect_steps(source: dict[str, list[str]]) -> list[Site]:
    sites = []
    for path, lines in sorted(source.items()):
        if not path.endswith(".cs"):
            continue
        for n, line in enumerate(lines, 1):
            if not STEP.search(line) or line.lstrip().startswith("//"):
                continue
            op, member = step_use(line)
            last = n
            if (op, member) == ("set", "IsEmbedded"):
                last += 3
                initializer = " ".join(s.strip() for s in lines[n:last])
                require(initializer == "{ IsEmbedded = embedded };",
                        f"{path}:{n}: unexpected step telemetry initializer")
            sites.append(Site(f"{path}:{n}-{last}", op, member))
    return sites


def check_steps(path: Path, definitions: dict, members, source: dict[str, list[str]] | None) -> tuple[int, int]:
    """Check readers, writers, publication and the three independent StepResult copies."""
    lines = path.read_text().splitlines()
    require(lines and lines[0] == STEP_HEADER, f"{path}: invalid step telemetry header")
    sites = []
    contracts = {}
    for number, line in enumerate(lines[1:], 2):
        label = f"{path}:{number}"
        row = line.split("\t")
        require(len(row) == 5 and len(row[-1].strip()) >= 12, f"{label}: missing step telemetry classification")
        ref, operation, member, policy, _ = row
        check_anchor(label, ref, policy, path.parent, definitions, contracts, source)
        sites.append(Site(ref, operation, member))
    require(sites and len({s.source for s in sites}) == len(sites), f"{path}: duplicate or absent step access")
    if source is not None:
        require(sites == detect_steps(source), f"{path}: step telemetry inventory differs from pinned source")
    written = {s.kind for s in sites if s.target in {"set", "initialize"}}
    written -= {"_stepTelemetryPublished", "StepsTelemetry"}
    declared = {m.member for m in members if m.owner == "ActionsStepTelemetry" and m.attribute == "DataMember"}
    require(declared and written == declared, f"{path}: unmatched step fields {sorted(written ^ declared)}")
    copied = [s.kind for s in sites if s.target == "copy"]
    require(sorted(copied) == sorted(METADATA), f"{path}: step result copies changed")
    return len(sites), len(written)
