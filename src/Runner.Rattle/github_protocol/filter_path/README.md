# Collection references through projections

The caller supplies the path to an existing candidate. For each
projection it supplies the candidate's slot and the requested slot
resolved in that same parent. An object uses its own lookup rules.
Arrays use a converted, in-bounds integer. Missing slots and invalid
conversions produce no result.

A wildcard keeps every immediate child, including an explicit null.
A named or indexed selection keeps only the resolved slot. The proof
splits an arbitrary sequence of selections into two parts and shows that
both must succeed. A wrong sibling anywhere in the path is decisive.

Consider a row with distinct `obj` and `other` dictionaries. In
`contains(github.event.rows.*.obj, github.event.rows[0].other)` the
candidate has the expected depth and root, but the second projection
selects a different slot. Even identical dictionary contents do not
make it a member. A different row can have a different order of keys,
so the resolved slot must be supplied separately for each parent.

This contract uses an identity for each retained collection. The fresh
wrapper built by the filter has no bearing on those member identities.
