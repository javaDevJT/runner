# Legacy job-request PATCH

Both SDK calls use the Requests resource at `5.1-preview.1` before
negotiation. The listener supplies a pool and request ID and uses
`Guid.Empty` for the compatibility query argument `lockToken`.
[The proof](src/lib.rt) combines the [resource table](../locations/README.md),
[lease model](../leases/README.md), [completion](../completion/README.md),
[member declarations](../queue_fields/README.md) and [formatter](../encoding/README.md).
It calls [the production wire policy](../../wire_rules/src/lib.rt) for the
orchestration header value and the task result spelling. The independent
contract requires the exact formatter result for every defined task, including
ordinal zero. Both claims are withheld on completion, even if both are present.

| Source | Renew | Finish |
| --- | --- | --- |
| Query | All-zero GUID lock | All-zero GUID lock |
| Additional header | `X-VSS-OrchestrationId` when a claim is available | None |
| Explicit body assignments | `requestId`, nullable `lockedUntil` left null by the runner | `requestId`, `finishTime`, `result` |
| Computed body members | Reading `Data` materializes an empty dictionary | Same |
| JSON enum | No result | Text, including `succeededWithIssues` and `canceled` |

For the header, take the first case-insensitive `orch_id` claim from
the job's system endpoint token. If that value is empty, take the first
`orchid` claim. The proof starts with those two selected values
(JobDispatcher.cs:105-122,385-395).

The formatter's one-argument constructor bypasses array wrapping.
Its other options stay false and it installs the camel-case enum
converter (VssJsonMediaTypeFormatter.cs:49-58,80-89). The [regression
theorem](proofs/Lib.antt) keeps this spelling distinct from the task
ordinal used internally. The getter-based member projection assumes
one serialization of a freshly constructed object. It makes no claim
about the order of JSON members or the representation of timestamp bytes.

See [the C# branches](sources.tsv) for the legacy plan-version gate.
The Run Service has its own renewal and completion requests.
