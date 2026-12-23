"""Read the pinned actions/runner sources as data. Never build or execute them."""

from __future__ import annotations

from hashlib import sha256
import os
from pathlib import Path, PurePosixPath
import re
import subprocess

COMMIT = "55f52e57985ab40b2bce0e5747564787525abaae"
PROJECTS = (
    "Runner.Common", "Runner.Listener", "Runner.PluginHost", "Runner.Plugins",
    "Runner.Sdk", "Runner.Service", "Runner.Worker", "Sdk",
)
FILE_COUNT = 818
DIGEST = "0ed90f98446cbc2a9a6cce5641964c73f6beaa7e7e8d0b37d7a3d851171dd8ab"
PROBES = "src/Misc/layoutbin/checkScripts"
HELPERS = {
    PROBES + "/downloadCert.js": "769dd6508501ab47614e42d277e895bdd4cc9af661e72b76b30027a3c2b40c9b",
    PROBES + "/makeWebRequest.js": "1aa56bd89e207c3927fa94e738998f559e11f49c8a365ee4d2d367caefa5d465",
}
SCHEMAS = {
    "src/Runner.Worker/action_yaml.json":
        "sha256:96bee1395cc79325210563142a0637f6a95d03a6b0958d88dd43e451f2d2cf57",
    "src/Sdk/DTPipelines/workflow-v1.0.json":
        "sha256:04e398bc0d1b4bb6768df0e3e78406eb5489b0ec7763cfb302863460e07f3215",
    "src/Sdk/WorkflowParser/workflow-v1.0.json":
        "sha256:37599daaf45dd1f53743f708f9b8427f90f06e3f889567ff988a09f5ef24bfb8",
}
REPO = Path(__file__).resolve().parents[3]


def require(condition: object, message: str) -> None:
    if not condition:
        raise ValueError(message)


def from_directory(root: Path) -> dict[str, bytes]:
    """A sparse export suffices. No dependency on a checkout's .git directory."""
    files = {}
    sources = [("src/" + name, pattern) for name in PROJECTS for pattern in ("*.cs", "*.json")]
    sources.append((PROBES, "*.js"))
    for project, pattern in sources:
        directory = root / project
        require(directory.is_dir() and not directory.is_symlink(), f"missing source directory {directory}")
        for path in directory.rglob(pattern):
            require(path.is_file() and not path.is_symlink()
                    and path.resolve().is_relative_to(root.resolve()), f"not a regular source file: {path}")
            files[path.relative_to(root).as_posix()] = path.read_bytes()
    return files


def from_history() -> dict[str, bytes] | None:
    """Read the exact tree with one batch, without fetching a missing baseline."""
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1", GIT_TERMINAL_PROMPT="0")

    def git(*args: str, **kwargs: object) -> bytes:
        return subprocess.run(
            ["git", "-C", str(REPO), *args], env=env, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, check=True, **kwargs,
        ).stdout

    try:
        git("cat-file", "-e", COMMIT + "^{commit}")
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None
    listing = git("ls-tree", "-rz", COMMIT, "--", *("src/" + name for name in PROJECTS), PROBES)
    paths = []
    ids = []
    for row in listing.split(b"\0"):
        if not row:
            continue
        info, path = row.split(b"\t", 1)
        suffix = (b".js",) if path.startswith(PROBES.encode() + b"/") else (b".cs", b".json")
        if not path.endswith(suffix):
            continue
        mode, kind, oid = info.split()
        require(kind == b"blob" and mode.startswith(b"100"), "unexpected source tree entry")
        paths.append(path.decode())
        ids.append(oid)
    raw = git("cat-file", "--batch", input=b"\n".join(ids) + b"\n")
    offset = 0
    files = {}
    for path, oid in zip(paths, ids):
        end = raw.index(b"\n", offset)
        name, kind, size = raw[offset:end].split()
        require(name == oid and kind == b"blob", f"missing Git blob for {path}")
        offset = end + 1 + int(size)
        files[path] = raw[end + 1:offset]
        offset += 1
    require(len(raw) == offset, "unexpected git cat-file output")
    return files


def validate(files: dict[str, bytes]) -> dict[str, list[str]]:
    """Lock the whole C# surface, including SDK helpers outside the cited slices."""
    helpers = {name: sha256(blob).hexdigest() for name, blob in files.items() if name.endswith(".js")}
    require(helpers == HELPERS, f"expected both original Node checks under {PROBES} at {COMMIT}")
    schemas = {name: "sha256:" + sha256(blob).hexdigest() for name, blob in files.items() if name.endswith(".json")}
    require(schemas == SCHEMAS, f"expected the embedded action and workflow schemas at {COMMIT}")
    count = len(files) - len(helpers) - len(schemas)
    digest = sha256()
    for path, data in sorted(files.items()):
        if path in HELPERS or path in SCHEMAS:
            continue
        digest.update(path.encode() + b"\0")
        digest.update(sha256(data).digest())
    require(count == FILE_COUNT and digest.hexdigest() == DIGEST,
            f"expected {FILE_COUNT} C# files from {COMMIT}, got {count}, "
            f"tree SHA-256 {digest.hexdigest()}. Check the sparse paths and LF line endings.")
    return {path: data.decode("utf-8-sig").splitlines() for path, data in files.items()}


def source_range(reference: str, source: dict[str, list[str]] | None) -> tuple[str, int, int]:
    match = re.fullmatch(r"(src/[A-Za-z0-9_./-]+\.(?:cs|js|json)):([1-9]\d*)-([1-9]\d*)", reference)
    require(match, f"expected path:start-end, got {reference!r}")
    path, first, last = match.groups()
    parts = PurePosixPath(path).parts
    start, stop = int(first), int(last)
    require(len(parts) >= 3 and ((parts[1] in PROJECTS and path.endswith(".cs"))
                                 or path in HELPERS or path in SCHEMAS)
            and ".." not in parts
            and "/".join(parts) == path and start <= stop, f"invalid source anchor {reference}")
    if source is not None:
        require(path in source and stop <= len(source[path]), f"missing source anchor {reference}")
        require(any(line.strip() and not line.strip().startswith("//")
                    for line in source[path][start - 1:stop]), f"empty source anchor {reference}")
    return path, start, stop
