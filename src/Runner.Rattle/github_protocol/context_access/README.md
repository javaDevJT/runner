# Worker context access

The [public execution context methods](sources.tsv) validate their
keys before using a typed context. On Linux the environment dictionary
uses exact keys. Runner and GitHub writes use ordinary dictionaries.
Output writes go through the [step name check](../step_scope/README.md)
and then delegate to the step context. Deferred writes reach those
routes at their own flush points.

A successful lookup with no matching key has a null result. A string
token with a null backing value instead yields an empty string. The
[getter proof](proofs/Lib.antt) distinguishes both from an invalid
dictionary or failed conversion. The payload decision separates
setting the event path from allowing [action setup](../webhook_payload/README.md)
to continue after an absent event.

The caller supplies the dictionary type check and observed token values.
Null keys and contexts without names are represented by empty spans at
the key validation and visibility checks. The proofs do not instantiate
a .NET dictionary or serialize user objects.
