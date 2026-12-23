"""Audit JobTelemetry construction, appends and queue merges in the pinned C#.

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
        owner, first, last = source_range(ref, source)
        require((target == "merge" and kind == "Queue")
                or (target in LISTS.values() and kind in TYPES), f"{label}: invalid telemetry target or type")
        package, _, function = policy.partition(".")
        require(function in definitions.get(package, {}), f"{label}: unknown telemetry policy {policy}")
        if package not in contracts:
            table = path.parent / package / "sources.tsv"
            contracts[package] = {name: ranges.split(",") for name, ranges, _ in
                                  (record.split("\t") for record in table.read_text().splitlines())}
        anchors = contracts[package].get(function, [])
        require(any(file == owner and a <= first and last <= b for file, a, b in
                    (source_range(r, source) for r in anchors)), f"{label}: {policy} lacks the telemetry anchor")
        sites.append(Site(ref, target, kind))
    require(sites and len({s.source for s in sites}) == len(sites), f"{path}: missing or duplicate telemetry site")
    if source is not None:
        require(sites == detect(source), f"{path}: telemetry inventory differs from pinned source")
    merged = sum(s.target == "merge" for s in sites)
    return len(sites) - merged, merged
