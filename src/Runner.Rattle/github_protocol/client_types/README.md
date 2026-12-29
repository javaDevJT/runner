# Two SDK type tables

VSS and raw connections both resolve the requested type first. An
interface or abstract type may have a registered implementation or a
first implementation attribute. A directly declared type wins over
a type-name lookup. A newly found type enters the simple-name table
before the assignability check. This write can survive an incompatible
type error. Concrete types bypass that table.

The client cache is a different table. A raw connection uses the
resolved type as its key. VSS uses the type and the
[requested area](../client_area/README.md), with an empty area for
client services. Two connections do not share client objects merely
because their addresses, settings or type names match.

The integer witnesses are injective identifiers for the observed CLR
types in a trace. The caller supplies equality of connection instances,
area GUIDs, and the host's reflection and compatibility results. Reflection
exceptions interrupt resolution before this normal return. No client is
constructed by these decisions.
