# VSS method signatures

For each of the 32 runner operations in the [SDK table](../locations/locations.tsv),
[these proofs](src/lib.rt) specify the declared parameter names and outbound
content and response types. The Python checker re-creates the [AnTT equations](specs/Lib.antt)
from the same checked source as the [resource proof](../locations/README.md).
The Rattle implementation groups operations separately by parameter position,
call family, and payload.

- `route` indexes the anonymous route-values object. These names are inputs
  to a server-supplied template. They do not determine the order of path segments.
- `query` indexes the list of possible query keys, including optional ones.
  Omitting one leaves the source indices unchanged. A key beyond the last
  argument returns `None`. Both selectors prove the common upper bound of seven.
- `spelling` gives the exact ASCII bytes for each key. Keep both `$` prefixes.
- `payloads` distinguishes a missing typed value from a raw HTTP response,
  a stream, or JSON. Updating records sends a collection wrapper and reads
  a list. Uploading a file reads a raw response, downloading reads a stream.

These predicates describe the SDK call before the runner chooses its
[arguments and credentials](../vss_client/README.md). The discovery and
formatter rules still apply. For field
declarations, see [queue](../queue_fields/README.md),
[timeline](../timeline_fields/README.md), and
[discovery](../discovery_fields/README.md).
