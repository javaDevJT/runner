"""Generate C11 checks for the Linux ABI of the reviewed Rattle imports."""

import re

from proof_inventory import ROOT, code_only, read, require, reviewed_imports


DECLARATION = re.compile(r"\bpub safe fn (\w+)\s*\(([^();]*)\)\s*(?:->\s*(\w+)\s*)?;")
SCALARS = {"i32": "int32_t", "u32": "uint32_t", "usize": "size_t"}
# A byte slice lowers to a borrowed pointer followed by its byte count.
PARAMETERS = {
    **SCALARS,
    "&[u8]": "const unsigned char *, size_t",
    "&mut [u8]": "unsigned char *, size_t",
    "&mut usize": "size_t *",
    "&mut i32": "int32_t *",
}


def signatures(source, imports):
    result = {}
    for name, parameters, returns in DECLARATION.findall(source):
        require(name not in result, f"Duplicate foreign declaration {name}")
        require(not returns or returns in SCALARS, f"Review the return type of {name}")
        args = []
        parameters = parameters.strip().removesuffix(",")
        for field in parameters.split(",") if parameters else ():
            key, sep, kind = field.partition(":")
            kind = " ".join(kind.split())
            require(key.strip().isidentifier() and sep and kind in PARAMETERS, f"Review the parameter types of {name}")
            args.append(PARAMETERS[kind])
        result[name] = f"{SCALARS.get(returns, 'void')} (*)({', '.join(args) or 'void'})"
    require(result.keys() == imports, "Could not account for every reviewed native signature")
    return result


def checks(root):
    imports = reviewed_imports(root)
    reviewed = signatures(read(root / "foreign-contracts.txt"), imports)
    source = signatures(code_only(read(root / "src/linux.rt")), imports)
    require(reviewed == source, "Linux signatures differ from the reviewed Rattle contracts")
    yield '#include <limits.h>'
    yield '#include "linux.h"'
    yield '_Static_assert(CHAR_BIT == 8 && sizeof(void *) == 8 && sizeof(size_t) == 8, "Linux x64 ABI required");'
    for name, signature in reviewed.items():
        yield f'_Static_assert(_Generic(&{name}, {signature}: 1, default: 0), "{name} ABI mismatch");'


if __name__ == "__main__":
    print("\n".join(checks(ROOT)))
