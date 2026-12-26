# OCI reference and digest recognition

The pinned regex has a greedy nonempty reference and a case-sensitive algorithm token. The allowed lengths are 64 hex digits for `sha256`, 96 for `sha384` and 128 for `sha512`. The production `record_rules::artifact_digest` predicate checks the complete combination. The second production call, `hex_field`, distinguishes a valid but short or long capture from malformed syntax. An explicit OCI entry reports the length mismatch separately. A bare entry can still fall back to a file.

The [scanner](../subject_scan/README.md) keeps the name untouched. Accepted subject digests contain the literal lower-case algorithm, a colon and the lower-case hex payload. These contracts validate supplied identifiers. They perform no lookup in a registry and make no claim about the referenced data.
