# Debugger JSON fields

Each field is qualified by its declaring type, including inherited protocol
members on the base message. The pinned declarations contain 154 properties
across 38 types. The model keeps the exact spellings of names such as
`clientID`, `adapterID`, `request_seq`, `__restart` and `event`.

The first component of `declaration` identifies the 68 local
`NullValueHandling.Ignore` annotations. The debugger's sending serializer
applies that setting globally. `sent` therefore omits all null properties
and preserves false, zero, empty strings and empty collections.
The sender's policy implies no required-field check on the reader.

The guard derives the AnTT clauses from [the inventory](../members.tsv).
For the tunnel, handshake, supported operations and capabilities, see
[diagnostics](../diagnostics/README.md).
