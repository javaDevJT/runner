"""Inventory the I/O boundaries in the pinned source, independently of its DTOs.

The patterns target call expressions and constructors used by this runner and
its SDK. This is an audit aid, not a whole-program C# or JavaScript call graph.
Every detected site needs exactly one reviewed classification. The full source
digest also catches new syntax and entry points outside these patterns.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
import re

from upstream import require, source_range
from vss import Location

CALL = re.compile(
    r"\b(?:"
    r"(?:HttpRequestMessage|HttpMethod|Send(?:2|Request|Json|WithRetry)?Async|"
    r"(?:Get|Put|Post|Patch|Delete|Head)(?:AsJson|FromJson)?Async|"
    r"(?:GetStream|GetString|GetByteArray|GetResponse|Download(?:Data|File|String|To\w*)|"
    r"Upload(?:Data|BlockBlob|Blob)?|OpenRead|OpenWrite|AppendBlock|Seal|CreateIfNotExists|"
    r"SendPing|Receive|AcceptTcpClient|AcceptWebSocket|CloseOutput|Close|"
    r"Connect(?:RunnerLongPollWebSocket|WebSocket)?|RunLongPollWebSocketProbe)Async|"
    r"GetHost(?:Addresses|Entry)(?:Async)?|WebRequest\.Create|(?<=\.)GetResponse\b|DownloadString)"
    r"|(?:_monitorSocket|_vsock|socket|client|_client)\??\.(?:Connect|Send|Receive)"
    r"|(?:appendBlobClient|blockBlobClient)\.CreateAsync"
    r"|(?<=\.)(?:GitFetch(?:NoTags)?|GitLFS(?:Fetch|Pull)|GitSubmoduleUpdate"
    r"|Docker(?:Login|Pull|Build|Run|Create))"
    r")\s*(?:<[^();{}=]+?>)?\s*\("
    r"|\bls-remote\s+--exit-code\b"
)
DECLARATION = re.compile(
    r"^\s*(?:(?:public|private|protected|internal|static|async|override|virtual|new)\s+)*"
    r"(?:Task|ValueTask|void|HttpResponseMessage|HttpRequestMessage)(?:<[^{};=]+>)?\s+\w+\s*(?:<[^>]+>)?\("
)
NODE_CALL = re.compile(r"\bhttps?\.(?:get|request)\s*\(")
KINDS = {"service", "transport", "probe", "host", "delegated", "sdk-only"}


@dataclass(frozen=True, order=True)
class Site:
    path: str
    number: int
    column: int
    call: str

    def __str__(self) -> str:
        return f"{self.path}:{self.number}:{self.column} {self.call}"


def detect(source: dict[str, list[str]]) -> list[Site]:
    sites = []
    for path, lines in sorted(source.items()):
        if path.endswith(".json"):
            continue
        expression = NODE_CALL if path.endswith(".js") else CALL
        for number, line in enumerate(lines, 1):
            if line.lstrip().startswith(("//", "/*", "*", "#")):
                continue
            declaration = DECLARATION.match(line)
            for hit in expression.finditer(line):
                if declaration and hit.start() < declaration.end():
                    continue
                call = re.split(r"[<(]", hit[0])[0].strip()
                sites.append(Site(path, number, hit.start() + 1, call))
    return sites


@dataclass(frozen=True)
class Boundary:
    reference: str
    kind: str
    rule: str
    purpose: str


def catalog(path: Path, locations: list[Location]) -> list[Boundary]:
    lines = path.read_text().splitlines()
    require(lines and lines[0] == "source\tkind\trule\tpurpose", f"{path}: invalid boundary header")
    entries = []
    for number, line in enumerate(lines[1:], 2):
        fields = line.split("\t")
        require(len(fields) == 4 and len(fields[-1].strip()) >= 12, f"{path}:{number}: incomplete boundary")
        entry = Boundary(*fields)
        require(entry.kind in KINDS, f"{path}:{number}: unclassified boundary")
        entries.append(entry)
    for row in locations:
        entries.append(Boundary(row.source, "service" if row.active else "sdk-only",
                                "locations.descriptor" if row.active else "-", row.operation))
    return entries


def check(path: Path, locations: list[Location], definitions: dict,
          source: dict[str, list[str]] | None) -> int:
    entries = catalog(path, locations)
    by_file = defaultdict(list)
    for entry in entries:
        filename, lo, hi = source_range(entry.reference, source)
        if entry.kind == "sdk-only":
            require(entry.rule == "-", f"{entry.reference}: inactive SDK code cannot claim a proof")
        else:
            package, _, name = entry.rule.partition(".")
            require(name in definitions.get(package, {}),
                    f"{entry.reference}: missing policy {entry.rule}")
        by_file[filename].append((lo, hi, entry))
    require(len({e.reference for e in entries}) == len(entries), "duplicate I/O range")
    if source is None:
        return 0
    sites = detect(source)
    used = set()
    for site in sites:
        matches = [entry for lo, hi, entry in by_file[site.path] if lo <= site.number <= hi]
        require(len(matches) == 1, f"{site}: expected exactly one boundary, got {len(matches)}")
        used.add(matches[0])
    unused = [entry.reference for entry in entries if entry not in used]
    require(not unused, f"I/O boundaries no longer contain a known call: {', '.join(unused)}")
    return len(sites)
