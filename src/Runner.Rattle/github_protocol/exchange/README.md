# Connection data and HTTP versioning

A [reported map save](../server_write/README.md) and a request for
services enable a read of the first response's service definitions.
The SDK faults at that read if the whole location-service object is
absent. A present object with an absent or empty list instead triggers
the [second GET](../server_reply/README.md). The authenticated-user
check runs before these outcomes.

[Connection decisions](sources.tsv) complement the [resource table](../locations/locations.tsv) and [transport policies](../transport/README.md). The runner's VSS channels bootstrap with GET `_apis/connectionData`. The [connection request](../connection_request/README.md) preserves the base query and renders both signed revisions. The wire pairs are `connectOptions`, `lastChangeId` and `lastChangeId64`. The reachable callers supply a signed Int32 revision and request either no service information or `IncludeServices`. Missing mappings or revision −1 force service discovery. An identity change aborts authentication. A newly written mapping that lacks the requested definitions can trigger an immediate full refresh.

When a resource catalog is absent, the VSS client can issue OPTIONS on `_apis/`. The response determines templates and supported versions. The SDK fills absent area and resource defaults, matches parameter names without regard to case and strips the wildcard marker on a placeholder. Empty slash components disappear. Optional parameters do not contribute text when absent. The default replacement flags leave extra values out of the URL and add the separately supplied query. The segment contract here covers one parsed placeholder. The [route scanner](../route_template/README.md) handles an entire template, and [the route arguments](../vss_path/README.md) provide the properties for each client method.

For an API version through major 1, the Accept header has a two-component `api-version` and a separate positive `res-version`, when available. Current versions use a combined `api-version`, with a preview suffix only when negotiated. The content type, if present, gets the combined form only when missing it. The [API version proof](../api_version/README.md) supplies the decimal formatting. URI parsing, non-ASCII case rules, header encoding and remote catalogs remain external.

The legacy job connection adds the throttling handler. It also installs a redirect handler when `Actions.EnableHttpRedirects` is enabled and `GITHUB_ACTIONS_RUNNER_NO_HTTP_REDIRECTS` is false. Any 3xx with a location receives at most one replay at this handler. The handler copies the method, version, headers, options and content (including its headers) and disposes the first response. The model treats the original components as opaque values and proves that the replay keeps them together. This describes the pinned code without asserting that every destination is trustworthy.
