# Serializer callbacks

The [source map](sources.tsv) separates a missing field from an allocated
empty value. `transition` follows the read and write hooks for issue data,
endpoint authorization parameters and matched agents. A successful read
clears the temporary buffer. A write copies only nonempty sources into it.
An empty source leaves the old target intact. After writing, the temporary
field is released. The [examples](proofs/Lib.antt) include a stale buffer
to prevent accidentally replacing that conditional copy with assignment.

`prepared` starts with a clean temporary field and obtains the actual wire
key from the [job](../incoming/README.md), [timeline](../timeline_fields/README.md)
or [queue](../queue_fields/README.md) descriptor. Copying dictionary entries
uses ordinal case-insensitive key equality. The caller reports collisions,
including those only visible to that comparer. The model tracks counts
and copy behavior. Dictionary contents and comparer internals are external.

`record` covers the list and map initialization that accompanies the
[timeline counter and attempt rules](../timeline_fields/README.md).
`compact` applies the string or collection callback to each affected
DataMember. Custom token writers can select a different outer representation
as described by the [job payload model](../payload/README.md).

`job` binds each collection to the job request's key and omission rule.
The callback leaves allocated empty steps and context data alone. Mask
hint equality, duplicate removal and the legacy container alias have
their own [mask](../mask_setup/README.md) and [payload](../payload/README.md)
contracts.
