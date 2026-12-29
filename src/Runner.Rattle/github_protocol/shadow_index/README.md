# Lazy indexing of compact dictionary pairs

An incoming list of `d` pairs already has a value order. The first
operation that needs an index installs a new dictionary and calls
`Add` for every stored key, including those after a requested match.
A duplicate or null key interrupts this work. With no subsequent
writes the installed index still names exactly the accepted prefix.
Enumeration uses the original list independently.

For an ordinary dictionary with `x: null`, `X: 8`, `z: 9` in wire
order, building the index raises at `X` and leaves only the slot for
`x`. Enumeration yields all three values. A case-sensitive dictionary
can index all three slots. Duplicate keys mean a repeated pair value
of `k`, not repeated JSON object properties.

Spelling and ignore-case classes are opaque handles. Equality within
each domain is an input. The loop invariants prove the retained prefix
and value order for arbitrary finite lists. This model assumes
successfully materialized non-null pair objects, no concurrent reads
or writes and no allocation failures. Exceptional data may abort the
real job before a second operation.
