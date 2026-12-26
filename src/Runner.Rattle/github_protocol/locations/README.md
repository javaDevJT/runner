# VSS discovery and route binding

The [wire table](locations.tsv) records every declaration in the three generated
clients, the two additional runner location lookups in handwritten clients and
five calls through named SDK resource constants. `runner` includes reachable
compatibility paths. `sdk-only` identifies operations without a runner caller
and the project-scoped artifact overloads. The artifact plugins pass a pipeline
and run ID. They do not pass a project.

The version column means major, minor and resource revision. It is the client
request before negotiation. The route and query columns name SDK arguments in
source order. A key's presence here does not imply serialization when it is null.
`-` denotes no corresponding input or typed return. The
[method signature proofs](../vss_shape/README.md) cover the parameter names,
positions, body and response types alongside this package's resource proof.
The five calls through named constants have manually transcribed descriptors
and extracted GUIDs. Their C# files are covered by the same source digest.

1. Populate the location catalog from the connection's location data. A client
   lacking a catalog can fall back to `OPTIONS _apis/`. Its all-hosts variant adds
   `?allHostTypes=true`. See `VssConnection.cs` lines 303–310 and
   `VssHttpClientBase.cs` lines 1050–1093 and 1271–1273.
2. Use the operation's exact GUID to select a template. Missing resources fail
   before sending the request. Do not derive a server URL from the C# method
   name. The server supplies route templates, minimum, maximum, released API
   version and resource revision.
3. `negotiate` uses order-preserving ranks of version values. Below minimum is an
   error. Above maximum the API drops to maximum with revision zero and preview
   only if maximum is unreleased. In range, take the smaller revision and keep
   preview if requested or unreleased. A positive initial revision requests
   preview. Major versions through 1 use the legacy Accept format. The SDK sets
   a missing API-version parameter on the content type when one is available.
   See `VssHttpClientBase.cs` lines 577–640 and 962–998.

The [AnTT equations](specs/Lib.antt) derive from the table. The
[implementation](src/lib.rt) independently groups related operations. The
proof covers every constructor, the exact GUID bytes, the combined lookup and
the negotiation bounds. The table never generates implementation code.
