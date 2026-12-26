# From service definitions to a VSS resource catalog

A connection can have two separate resource caches. The provider can
already have a populated catalog. If it lacks one, it tries to find
service definitions, refreshes once if necessary and filters out rows
whose resource version is zero or negative. Only a nonempty result
populates the provider catalog. Each new client also has its own
collection. It adopts the provider's catalog only when empty.

If neither supplied a catalog, the client sends `OPTIONS` to `_apis/`.
Even a null reply results in an allocated empty collection after
`AddResourceLocations`. An absent ID in a populated collection does
not trigger another discovery. [Request construction](src/lib.rt)
distinguishes a missing ID from an unsupported API version before
applying the [negotiation contract](../api_version/README.md).

## Identity and ordering

The [projection](specs/Lib.antt) uses service type for area, display name
for resource name, relative path for route template and no route name.
The loop invariant preserves order and multiplicity of positive-version
definitions. The ID index rejects any unequal duplicate, checking all
nine fields including route name and the three version fields.
An equal duplicate updates the ID index without duplicating the entry
under the area and name. The secondary key joins the current-culture
lowercase spellings with one colon, treating null as empty.

An opaque identity represents a decoded value under .NET equality,
with zero reserved for null. The host supplies these identities and
the current-culture case conversion. Version negotiation accepts
nonnegative major, minor and revision numbers as documented in its
own model. The [examples](proofs/Lib.antt) cover duplicate handling,
nonpositive definitions, discovery on an empty provider and failure
before constructing a request.
