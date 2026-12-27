# Explicit composite identifiers

The template converter first reserves all supplied nonempty IDs. Even an
explicit name on a later step can prevent an earlier step from taking
that generated name. The caller supplies the result of membership in
the scope's `OrdinalIgnoreCase` set. Empty describes a missing ID after
conversion. A supplied empty value may already have failed the schema.

The pinned `TryAddKnownName` rejects invalid spelling only when the
identifier also has fewer than 100 UTF-16 units. At 100 or more, that
specific rejection is bypassed. The duplicate check still applies. This
documents an upstream edge case and makes no assertion that the hosted
workflow validator accepts such an ID.
