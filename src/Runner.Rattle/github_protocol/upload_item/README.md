# Event names and upload query values

The [joined path](../upload_prefix/README.md) goes through two distinct
transformations. Replacing every backslash yields the name reported by
the SDK to upload trace and progress handlers. The SDK then normalizes
a separate copy for the query. It preserves dot segments and collapses
adjacent separators. The caller tests field inclusion before doing so.

The [proofs](proofs/Lib.antt) reuse the [SDK component scan](../query_fields/README.md)
over UTF-16 units. A nonempty input to `field` represents a nonblank item
constructed with an inserted slash. For a slash-only name the query
contains an empty value. URI encoding, Unicode fallback and local file
access sit outside this transformation.
