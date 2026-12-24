# Direct operations

[The table](routes.tsv) covers direct HTTP requests, WebSocket roles and the
Node check helper's proxy tunnel. A row names an operation, address owner,
method, path suffix, credential source, ordered query schema, request and
successful reply. Its final columns link a decision contract and the C# or JS
evidence. The separate [locations table](../locations/locations.tsv) covers
the VSS APIs whose URLs are server-provided resource templates.

Follow the operation to its [composed request](../direct_request/README.md).
The [source check](../wire.py) requires a policy anchor inside each row's
evidence and a one-line anchor for each dispatch. It distinguishes the
WebSocket connect and send, client setup, the two Node helper scripts,
the CONNECT tunnel and the HTTPS request inside it. Its 53 references
share 45 physical call lines. Both counts are at the pinned revision.
For the four administration operations it also checks the caller's
response type, method, three-attempt argument and body against the
corresponding switch branch in the shared request helper.

- `-` denotes an empty suffix, an empty query contribution or no request body.
  Existing query data on a supplied URL may still be significant. A trailing
  `?` marks a conditional parameter. Braces denote escaped or formatted values
  provided at runtime. A path starting with `/` is rooted at the authority.
- `@Type` points to the original declared members in
  [members.tsv](../members.tsv). Anonymous bodies are listed by source key.
  A response tag describes the successful decoder, a status check or a
  fallback. DELETE on the registration API still calls the generic runner
  decoder and discards the result. A WebSocket body is a message after
  connection. Socket operations use an HTTP upgrade through the platform.
- `Scope` is the hosted or GHES organization, repository or enterprise
  actions root. `Api` is the API root. The Basic PAT input is UTF-8
  `github:{PAT}`. The runner token travels as `RemoteAuth`. Retry headers and
  token fallback are specified in [registration](../registration/README.md).
- The broker uses configured runner credentials. `JobReference` comes
  from the job notification and takes that runner credential for acquisition.
  `Job` means the job's own system connection. The worker, lease and Results
  clients use its credential. Launch uses the job variable
  `system.github.launch_endpoint` and Results uses
  `system.github.results_endpoint`. The two streams use `FeedStreamUrl`.
- `SignedBlob` uses the supplied URL's query. Azure SDK requests use its
  SAS credential. See [reporting](../reporting/README.md) for block and
  append blob headers, retries and metadata ordering. `ArchiveAuth` and
  `PackageBearer` refer to the conditional rules in
  [archives](../archives/README.md) and [updates](../updates/README.md).
- `Probe` includes configured checks, job-provided diagnostics and a broker
  socket probe. The compatibility checks distinguish GET with a successful
  status and header from POST with the expected header. The Node helper
  sends a separate proxy credential on CONNECT when configured.

[wire.py](../wire.py) checks the policy, declaration and source references
and the exact generated [AnTT definitions](specs/Lib.antt). The handwritten
Rattle functions must establish the same selection for every operation.
[Additional proofs](proofs/Lib.antt) pin the acquisition boundary, the three
Run Service decoders, the signed uploads and the different console fallbacks.

The path and query contracts describe templates. They leave URI escaping,
network activity and parsing to the implementation. An evidence token is a
source anchor for review. A match does not by itself establish control flow.
