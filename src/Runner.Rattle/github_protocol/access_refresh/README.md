# Updating access mappings and service definitions

On an access mapping, a missing virtual directory differs from a supplied
empty one. Only the former enables the compatibility rewrite. For a server
directory of `/`, trimming the suffix produces the empty string. A matched
point still loses its trailing slashes. A nonmatch keeps the original.

Duplicate monikers retain the first object, spelling and service owner.
The last row supplies the three mutable properties. A service definition
instead replaces the complete row at its service type and identifier.
The moniker comparer uses ordinal comparison ignoring case. The service
type comparer uses the current culture ignoring case. Both comparisons,
the UTF-16 counts after trimming and the suffix test are observations.

The [zone contracts](../access_mappings/README.md) apply only after a
nonempty mapping update. An unchanged null point can still fault in the
zone scan. These [examples](proofs/Lib.antt) stop at each named decision.
