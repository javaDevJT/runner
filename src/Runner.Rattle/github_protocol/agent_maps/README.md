# Replaying agent properties and links

The VSS replacement path starts with a returned agent. The two backing dictionaries can survive the write unchanged, including allocated empty maps. A newly constructed agent has neither map. The tenant registration route builds its own [request dictionary](../registration_forms/README.md).

* `property` covers normal validation for an individual insertion. A duplicate under the property comparer is an error for Add and a replacement for the indexer. A missing or invalid property name fails before either write. `wrapped` applies the [property serializer](../property_items/README.md) to a non-null entry, preserving the spelling enumerated by the dictionary. A missing conversion is an error here.
* `shape` distinguishes a link object, an array of links and an already typed value. The host supplies success for the requested Json.NET conversion. Empty relation names are rejected. Whitespace alone is allowed. `valid` checks every entry in the deserialized dictionary before the converter returns an object. `emitted` also requires a returning validation callback if one is installed.
* `href` maps an actual link object to its single declared member. A null URL retains that member. Array entries use the same object contract. Relation names use ordinal comparison, so case variants can coexist.

The boundary starts after dictionary decoding. Duplicate raw JSON tokens, bypasses of default validation, the contents of external callbacks and the server's interpretation of a PUT remain outside this contract.
