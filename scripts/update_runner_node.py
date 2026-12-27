#!/usr/bin/env python3
"""Produce one reviewable patch for both Linux Node archives and their digests."""

import argparse
import difflib
import json
from pathlib import Path
import re
import subprocess
import sys


MODULE = Path("src/Runner.Rattle/MODULE.bazel")
ROOT = Path(__file__).resolve().parent.parent
VERSION = r"24\.[0-9]+\.[0-9]+"
DIGEST = r"[0-9a-f]{64}"


def fetch(host, path):
    if host not in {"nodejs.org", "api.github.com"} or not path.startswith("/"):
        raise ValueError("Unexpected publisher or asset path")
    response = subprocess.check_output([
        "curl", "--disable", "--proto", "=https", "--silent", "--show-error", "--retry", "3",
        "--max-time", "30", "--write-out", "\\n%{response_code}", f"https://{host}{path}",
    ], text=True)
    body, _, status = response.rpartition("\n")
    if status == "404" and host == "api.github.com":
        return None
    if status != "200":
        raise RuntimeError(f"Publisher {host} returned HTTP {status}")
    return body


def version_key(value):
    return tuple(map(int, value.split(".")))


def latest(index):
    return max((item["version"][1:] for item in index
                if re.fullmatch("v" + VERSION, item["version"]) and "linux-x64" in item["files"]),
               key=version_key)


def checksums(version, sums, release):
    archive = f"node-v{version}-alpine-x64.tar.gz"
    if release["tag_name"] != f"v{version}" or release["draft"] or release["prerelease"]:
        raise ValueError("Expected the corresponding stable Alpine release")
    alpine = [asset.get("digest") for asset in release["assets"] if asset["name"] == archive]
    if len(alpine) != 1 or not re.fullmatch("sha256:" + DIGEST, alpine[0] or ""):
        raise ValueError("Expected one GitHub SHA-256 for the Alpine asset")
    linux = re.findall(rf"^({DIGEST}) +node-v{re.escape(version)}-linux-x64\.tar\.xz$", sums, re.M)
    if len(linux) != 1:
        raise ValueError("Expected one published Linux x64 SHA-256")
    return {"linux": linux[0], "alpine": alpine[0].removeprefix("sha256:")}


def update(source, version, digests):
    if not re.fullmatch(VERSION, version):
        raise ValueError("Expected a stable Node 24 version")
    previous = set()
    for platform in ("linux", "alpine"):
        block = re.findall(rf'http_archive\(\n    name = "node24_{platform}_x64",\n(?:    [^\n]*\n)+\)', source)
        if len(block) != 1 or not re.fullmatch(DIGEST, digests[platform]):
            raise ValueError(f"Invalid {platform} archive configuration")
        current = block[0]
        versions = re.findall(rf"v({VERSION})", current)
        old_hash = re.findall(rf'sha256 = "({DIGEST})"', current)
        if len(versions) != (3 if platform == "linux" else 2) or len(old_hash) != 1:
            raise ValueError(f"Unexpected {platform} version or digest fields")
        previous.update(versions)
        if len(previous) != 1 or version_key(version) < version_key(versions[0]):
            raise ValueError("Node archives must start in sync and cannot be downgraded")
        if versions[0] == version and old_hash[0] != digests[platform]:
            raise ValueError(f"Published {platform} digest changed for an existing release")
        replacement = current.replace(f"v{versions[0]}", f"v{version}").replace(old_hash[0], digests[platform])
        source = source.replace(current, replacement)
    return source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="apply the patch to MODULE.bazel")
    args = parser.parse_args()
    version = latest(json.loads(fetch("nodejs.org", "/dist/index.json")))
    alpine = fetch("api.github.com", f"/repos/actions/alpine_nodejs/releases/tags/v{version}")
    if alpine is None:
        print(f"Waiting for the Alpine build of Node {version}", file=sys.stderr)
        return
    release = json.loads(alpine)
    sums = fetch("nodejs.org", f"/dist/v{version}/SHASUMS256.txt")
    source = (ROOT / MODULE).read_text()
    replacement = update(source, version, checksums(version, sums, release))
    if args.write:
        if replacement != source:
            (ROOT / MODULE).write_text(replacement)
    else:
        print("".join(difflib.unified_diff(source.splitlines(True), replacement.splitlines(True),
                                           f"a/{MODULE}", f"b/{MODULE}")), end="")


if __name__ == "__main__":
    main()
