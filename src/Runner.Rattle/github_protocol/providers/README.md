# VSS provider resolution

A resource GUID identifies an operation. A location-area GUID identifies
which provider should supply that operation's catalog. The [lookup](src/lib.rt)
keeps the two lookups separate. The [examples](proofs/Lib.antt)
follow a direct mapping, a remote root and a provider-cache race.

1. An empty area or self reference goes straight to the local provider.
   Other requests query both instance ID and type. A match against
   either, or the on-premises TFS type, also chooses the local object.
2. The first remote request seeds a URL cache with the local self
   reference when available. If another initializer wins the atomic
   exchange, use its cache. A GUID hit then needs no further lookup.
3. Look for a direct `LocationService2` pointer. When absent, an
   ordinary area can ask the root provider. Resolving the root uses
   the same `remote` rule with `Root` and cannot recurse. Application
   also disables recursion. No lookup on a null or local root is made.
4. Normalize a nonempty pointer with a final slash. Reuse a URL hit.
   Otherwise construct a provider using the same credentials with a
   30-second timeout. If the current connection was established, the
   new provider also connects with no requested options. A concurrent
   URL insertion can win. Cache its winner under the area GUID.
5. Read the selected provider's self reference for the base URI. Create
   the client with explicit settings and credentials if supplied, or
   share the original pipeline. Get the catalog from the same object.

The [source table](sources.tsv) distinguishes URL lookup from GUID lookup
and the two independent races. Zero denotes the original provider
object. Host observations supply provider identities, GUID comparisons,
root lookup result, pointer values, URL-cache results under .NET
ordinal case-insensitive comparison, and URI validity. Cache operations
are modeled at their observed order. This proves the choice for any such
history without assuming that concurrent calls see the same entries.
A missing pointer and an empty but present pointer remain distinct.
