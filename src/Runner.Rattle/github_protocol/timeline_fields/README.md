# Timeline, plan events and worker VSS fields

[The field map](src/lib.rt) covers 140 declarations on 26 types. Timeline
and log references, action references and results, plan events, issues,
telemetry, artifacts and file items each retain their own contract.
The base timeline reference lives in [incoming](../incoming/README.md).
[Publication](../publication/README.md) relates records to execution order.
The artifact's `signedContent` is a nested object with its own `url` and
`signatureExpires`. The parent artifact also has a separate `url`.

A timeline record's `RecordType` property is serialized as `type` and its
`TimelineId` is ignored. A task attachment has its own serialized
`timelineId`. Missing error, warning and notice counts become zero. The
callback clamps the attempt to one or higher, initializes empty issue and
history lists and reconstructs the variable dictionary with an ordinal
case-insensitive comparer (TimelineRecord.cs:98-99,345-389). The
`normalize` proof accepts even negative signed inputs and handles any of
the three counters. The comparer and list contents are outside that proof.

The SDK marks four file item fields as required. The descriptor preserves
that attribute independently of whether a serializer omits a default.
[Declared names and inclusion](specs/Lib.antt) come from the [original
member ranges](sources.tsv). Parsing invalid JSON is a separate concern.
