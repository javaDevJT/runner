# Payload choice for a GitHub event

The [event classifier](../../workflow_rules/src/lib.rt) feeds both
[the typed getter](../context_access/README.md) and the
[webhook sequence](../webhook_payload/README.md). A missing key skips
the file write. A present null reaches an invalid instance call in
the [C# getter](sources.tsv). A string stays literal, including an
empty string or text that looks like JSON. Other readable values use
the caller's indented rendering.

The [proofs](proofs/Lib.antt) distinguish an absent value from a failed
conversion. They show that a successful write publishes the path,
a failed write preserves its old value and a missing hook file stops
before directory creation. The return tuple records whether a write
was attempted, the resulting path identity and permission to continue.
Its postcondition is independent of the string flag and byte length.

These decisions assume a typed GitHub parent and successful rendering
of non-null tokens. They do not equate arbitrary JSON serializers or
verify UTF-8 file writes, permission changes or path ownership.
