# VSS calls issued by the Linux runner

Read the [SDK signatures](../vss_shape/README.md) first. The
[caller proof](src/lib.rt) narrows the signatures to the arguments passed
by the pinned runner. Each source index survives as a lookup key even when
earlier optional parameters drop out. It does not name a position in the
rendered URL.

| Client | Connection and credential | Explicit timeout in seconds |
| --- | --- | --- |
| Generic | The provisioning connection for register and remove. The saved primary credential for verification and the listener's self-update and config calls. The worker's system endpoint for the outdated-runner check. | 100 |
| Messages | The listener's primary connection for sessions and queue messages. | 60 |
| Requests | A separate primary connection for job lookup, renewal and finish. | 60 initially. Renewal recovery requests 30. A successful renewal after errors restores 60. |
| Acquisition | The configured runner server with the primary credential for a job reference with no Run Service URL. | 100 |
| Worker | The job's system connection, including crash reporting through the legacy job server. | Factory default |
| Pipelines and Files | The plugin's first matching system connection. Files clones it and sets a [600-second minimum](../artifacts/README.md). | No explicit establishment argument |
| Catalog | The SDK resolves the service definition within the calling connection. | Inherited |

`Provision` includes the configuration or removal credentials obtained
for that specific operation. The worker selects a single endpoint while
the plugin's initialization uses the first matching endpoint. The
[endpoint binding](../bindings/README.md) and [registration](../registration/README.md)
proofs cover the corresponding selectors. The timeout column describes the
argument to the connection factory before its [environment settings](../transport/README.md).

## Query behavior

- Pool discovery requests only `poolType=Automation`. Agent lookup uses pool
  zero, optionally sends the name, and sets `includeCapabilities=False`.
  Removal also uses pool zero. Add and replace keep the configured pool.
- Legacy polling always sends the session ID, status, version, `Linux`, `X64`,
  and lowercase `disableUpdate`. Only the cursor can be absent. See
  [the handshake](../handshake/README.md) for the distinct broker slots.
- Renew and finish include `lockToken` with the all-zero GUID.
  Request lookup omits `includeStatus`. See [the PATCH body](../queue_patch/README.md).
- The self-updater asks for `$top=1` and `includeToken=True`. An exact
  version lookup still requests a token. The worker warning checks five
  versions with `includeToken=False`. The [paired theorems](proofs/Lib.antt)
  preserve the credential and query policy together.
- GetTimeline requests `includeRecords=True` without a change ID. Resolve
  sends the job ID. The artifact plugin does not request expansion,
  download tickets or a shallow list. The file scope is the all-zero GUID.
  The raw path is tested for nonemptiness before normalization. The two
  default service-definition flags add no query parameters.

`argument` returns `None` for an omitted slot. For a present slot, `literal`
returns the exact fixed text or indicates that caller data is still needed.
[Query assembly](../query_fields/README.md) applies those results and the
[component encoder](../query_codec/README.md). The [route rules](../vss_path/README.md)
bind the declared properties before template substitution.
