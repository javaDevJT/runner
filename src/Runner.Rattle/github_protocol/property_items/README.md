# SDK property items

The shared collection is a dictionary on [agents and pools](../queue_fields/README.md)
and [identities and service definitions](../discovery_fields/README.md).
The property itself is omitted when null. An allocated empty dictionary
still has a field. Its [key casing](../encoding/README.md) is preserved.

The [reader](src/lib.rt) uses both exact keys `$type` and `$value`
together. If either is absent, it takes the first two values in
enumeration order, ignoring their keys. An unsupported type in a named
wrapper is an error and never triggers the positional fallback. Null
returns null. Boolean, bytes, date, float, integer and string tokens
use ordinary scalar deserialization.

The non-null writer converts an enum to its decimal text, validates
the result as a string and sends `System.String`. Other supported
types keep their own full name and value. [Property bounds](../property_values/README.md)
apply before the ordered pair of wrapper members is emitted.
The [round-trip theorem](proofs/Lib.antt) covers all 17 declared type
names. The guard compares the set directly with the source dictionary.

The caller supplies the JSON token class, property lookup results,
the values' type strings and the outcome of CLR textual conversions.
ASCII folding implements the protocol type spellings. The proof
covers dispatch and validation, leaving JSON token conversion and
the CLR value objects to the host.
