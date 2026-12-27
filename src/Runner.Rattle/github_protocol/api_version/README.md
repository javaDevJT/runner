# API versions from descriptors to HTTP parameters

The [catalog](../locations/README.md) gives each operation a major
version, minor version and resource revision. The version constructor
sets preview when that initial revision is positive. The [model](src/lib.rt)
derives this bit from the descriptor before looking at the advertisement.
The caller cannot independently disable it.

| Requested operation and catalog | Negotiated Accept value |
| --- | --- |
| GetAgents, released 6.0, supports revision 2 | `6.0-preview.2` |
| GetAgents, released 6.0, supports revision 0 | `6.0-preview` |
| GetAgents, maximum and released 5.2 | `5.2` |
| GetAgents, minimum 6.1 | No supported version |

A downgrade discards the requested revision and preview flag. The
downgraded version still gets a preview suffix when it exceeds the
released version. With a supported API, the revision is capped while
the original preview flag survives. A positive capped revision is
printed only as part of a preview suffix in the combined form.

For major versions zero and one, Accept separates `api-version` and
positive `res-version`. A body with a Content-Type header gets the
combined `api-version` only if it is missing. The [examples](proofs/Lib.antt)
check the literal byte strings. The assumed catalog input uses
nonnegative revision numbers and two-component versions. `before`
proves the numeric ranking used by the negotiated request respects
lexicographic order for arbitrary pairs of 32-bit components.
