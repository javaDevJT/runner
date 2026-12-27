"""Require execution of each reviewed Linux import in the native test binary."""

import gzip
import json
from pathlib import Path
import sys

from proof_inventory import ROOT, require, reviewed_imports


def check_native_coverage(root, reports):
    imports = reviewed_imports(root)
    seen = set()
    for stem in ("process", "http_process"):
        with gzip.open(reports / f"{stem}.gcov.json.gz", "rt", encoding="utf-8") as stream:
            files = json.load(stream)["files"]
        source = root / f"{stem}.c"
        matches = [entry for entry in files if entry["file"] == str(source)]
        require(len(matches) == 1, f"Expected one coverage record for {source}")
        for function in matches[0]["functions"]:
            name = function["name"]
            if name in imports:
                count = function["execution_count"]
                require(name not in seen, f"Duplicate coverage record for {name}")
                require(type(count) is int and count > 0, f"Native test did not exercise {name}")
                seen.add(name)
    require(seen == imports, f"Missing native coverage for {sorted(imports - seen)}")
    return len(seen)


if __name__ == "__main__":
    try:
        count = check_native_coverage(ROOT, Path.cwd())
    except (KeyError, TypeError, ValueError, OSError, EOFError) as error:
        sys.exit(f"Native coverage check failed. {error}")
    print(f"Native tests exercised all {count} reviewed Linux imports.")
