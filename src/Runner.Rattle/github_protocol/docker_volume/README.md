# Direct Docker volume options

Both command builders give the source and target separate pairs of quotes. They add one backslash before each literal quote. A backslash or newline by itself survives. The [environment encoder](../docker_option/README.md) uses different escaping.

The [renderer](src/lib.rt) starts with a parsed mount or with a raw string and its observed colon split. It composes the [mount parser](../container_fields/README.md) with the direct command grammar, including anonymous read-only targets and an explicitly empty source. The list preserves order and duplicates. The [examples](proofs/Lib.antt) also cover quotes on both sides of the separator.

The result is text in the upstream options list, before process argument splitting. Hook JSON uses separate fields. This specification grants no access to a host path. The native runner independently restricts mount sources and destinations.
