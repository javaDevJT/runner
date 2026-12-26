# Port declarations before container creation

`ContainerInfo` inserts each declared string into an ordinary dictionary as both key and value. Reassignment of the same key cannot introduce another port. The [inductive proof](proofs/Lib.antt) establishes that insertion remembers a port, inserting a known port is a no-op, and adjacent repetitions at any point in the fold preserve all following entries.

A hook receives the resulting values as strings. The direct Docker command adds `-p ` to each value. Neither path parses numbers at this stage. A pair such as `53/UDP` and `53/udp` contains two distinct declarations. The [published port parser](../docker_ports/README.md) handles Docker's later response.

The model uses decoded non-null strings, the ordinal list search from the [resolution policy](../resolution_policy/README.md) and .NET dictionary insertion order for assignments without removal. It does not validate Docker's port grammar, allocate host ports or authorize bindings.
