# Route dictionary

The generated VSS operations start with an anonymous object or with no
route values. The ordinary dictionary first gets `area` and `resource`
when each exact spelling is absent. The client then copies the dictionary
using ordinal case-insensitive comparison. A collision fails even if no
placeholder references that key. For example, an existing `Area` does
not suppress insertion of `area` and the copy fails.

The [dictionary proof](src/lib.rt) works over all entry lists. The
[examples](proofs/Lib.antt) cover an explicit empty value, a case collision
and a wildcard. All keys at the pin are ASCII. Preserve other bytes
literally. The scope is the SDK's declared keys and ASCII case variants,
with no claim of general Unicode case equivalence. Values are the strings
produced by the caller's formatting. A null value is projected to an empty
string with its key still present. Both append zero bytes with the default
route flags.

Strip one initial asterisk from a placeholder, look up the entire remaining
name and return the supplied text verbatim. An absent key appends nothing.
The route renderer decides how to join the adjacent literal text.
