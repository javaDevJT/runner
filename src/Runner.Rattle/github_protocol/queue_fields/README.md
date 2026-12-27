# VSS pool, agent, queue and package fields

[The field map](src/lib.rt) covers 98 declarations on 15 types, including
the pool base class, authorization key, queue request, update package,
diagnostic metadata and connectivity report. Inherited agent reference
members are in [fields](../fields/README.md).

The lock token is explicitly ignored by the serializer. The PATCH client
places the all-zero token in the query. The request ID is included even at
zero. A nullable result of zero denotes success and is present. The
non-nullable pool and plan IDs have different default handling.

The `Data` getter creates an empty dictionary when first read. Its
`EmitDefaultValue=false` tests null, so an empty dictionary remains
eligible. Matched agents follow another path. The callback materializes
a serialization list only if at least one agent matched, then clears the
temporary list (TaskAgentJobRequest.cs:275-287,367-407).

The [declaration checker](../vss_payload.py) derives the expected wire
names, inclusion rules and required flags from the [pinned ranges](sources.tsv).
A caller supplies the value state after construction and callbacks.
