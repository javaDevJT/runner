# Shared VSS HTTP transport

This package is a pure decision baseline for the Linux x64 actions/runner SDK
snapshot at `55f52e57985ab40b2bce0e5747564787525abaae`. The source map names the
original C# branches. Functions specify decisions and selected field values.
They do not send requests, parse bytes, wait, or hold credentials.

## Handler and retry policy

Both `VssUtil.CreateConnection` and `GetHttpRequestSettings` accept signed
Int32 overrides. `factory_retry` clamps `GITHUB_ACTIONS_RUNNER_HTTP_RETRY` to
3 through 10 and defaults to 3. `factory_timeout` clamps a successfully parsed
`GITHUB_ACTIONS_RUNNER_HTTP_TIMEOUT` to 100 through 1,200 seconds. Only
missing or invalid input preserves a [requested timeout](../vss_client/README.md),
including the shorter session and renewal values. Without either input, the
timeout is 100 seconds. Parsing is an observation supplied to both contracts
(VssUtil.cs:69-87,138-156).

`request_settings` captures the SDK defaults. The SDK enables compression,
`Expect: 100-continue`, local proxy bypass, FedAuth redirect suppression, proxy
use and gzip decompression. It disables automatic redirects, HTTP/1.1,
pre-authentication and cookies. It sets `MaxRetryRequest` to 3 and applies a
100-second send timeout. The runner handler factory
passes its `RunnerWebProxy`. If the parsed
`GITHUB_ACTIONS_RUNNER_TLS_NO_VERIFY` value is true, it installs the dangerous
accept-any-certificate callback. The model takes the parsed boolean as input.

`pipeline_plan` places the credential handler innermost on all three VSS
connection paths. A positive `MaxRetryRequest` adds the retry delegate.
The builder runs whenever a delegate is present. `client_timeout_disabled` records `HttpClient.Timeout =
-1ms`. The transport handler applies the configured send timeout instead.
`expect_continue_after_response` models the handler clearing its
`Expect: 100-continue` state after a response that is not an authentication
challenge.

`retryable_status` covers 502, 504, 503 and 429, with the VSS host-offline
response header veto. `response_is_success` also accepts 101 Switching
Protocols. The handler starts at attempt one, clears `X-Is-Retry` each time, adds
`X-Is-Retry: 1` after the first attempt, and schedules another request only when a
retry is allowed and an attempt remains. It prefers a parsed, clamped
`Retry-After` delay, otherwise it uses exponential backoff. Header parsing,
date conversion, transient socket classification, sleeping and retry telemetry
are outside the pure functions. `retry_loop_action` rethrows a
`TimeoutException` immediately. A terminal
`HttpRequestException` is thrown after the retry loop. A final HTTP response is
returned to `VssHttpClientBase` for its status handling.

The SDK's base `VssHttpRetryOptions` has five retries, a 10 second minimum,
10 minute maximum and 1 second coefficient. Low priority multiplies the attempt
budget by ten and doubles minimum backoff. `VssConnection` separately defaults
`MaxRetryRequest` to 3 and passes that into the handler constructor, so its
normal request budget is four sends. A low-priority connection request has a
budget of forty. `default_retry_profile` binds the standalone options defaults,
while `retry_handler_attached` models the connection's positive-setting gate.
The handler selects per-request retry options for the attempt count and
backoff, but its response filter and maximum backoff still read the handler's
`m_retryOptions`. This baseline leaves that SDK detail visible in this note.

`throttling_reportable` captures the paired nonempty first-value requirement
for `VSS-RateLimit-Delay` and `VSS-RateLimit-Reset`. Parsing them as a floating
delay and integer Unix expiration, constructing the UTC timestamp, and calling
the reporter are effects beyond this model.

## Credentials, redirects and timeouts

`auth_action` models the generic `VssHttpMessageHandler` challenge loop, not
OAuth grants. The loop permits the initial request plus three token retries,
stops when no provider exists or prompting is blocked, and stops after a
`VssAuthenticateError` on an already retried request. If a retry follows a 407
and the token implements `ICredentials`, those credentials are also attached to
the proxy. Other token application remains opaque. The actual provider, token
refresh, response disposal, `VssUserData` mutation and unauthorized message
construction are not modeled.

`cancellation_action` separates caller cancellation, which is rethrown, from
the handler's send-timeout cancellation, which becomes `TimeoutException`.
`connection_timeout_retry` captures the independent location connection-data
loop's one retry after `TimeoutException`. These are distinct retry layers.

## Connection discovery and routes

`location_source` keeps empty or self-referencing areas on the local provider.
Matching the instance ID or type, or running on premises, also keeps
resolution local. Other locations traverse to a remote
provider. When the resource catalog is absent, `location_discovery_path`
selects the OPTIONS request at `_apis/` or
`_apis/?allHostTypes=true` for the all-hosts call. Resource IDs, route templates,
version negotiation and location tables have [separate proofs](../locations/README.md).

`concat_uri` specifies the string join in `VssHttpUriUtility.ConcatUri`. Its
inputs are already extracted path components after the SDK's
`GetLeftPart(UriPartial.Path)`, trailing-slash trim and leading-slash trim.
`base_query` includes the leading `?` when present. The
[route renderer](../route_template/README.md) supplies the relative text.
The [query contracts](../query_fields/README.md) cover the separate addition
and escaping of named parameters. URI parsing, canonicalization and fragment
handling are host behavior.

## JSON response boundary

Requests default their Accept media type to `application/json`. The caller of
`body_action` supplies `has_content` and `is_json` as facts from the SDK checks.
Content is absent for 204, HEAD, missing headers, or a known zero length. JSON
requires the case-insensitive media type to equal `application/json`. A parsed
JSON collection unwraps the `Value` field except for byte arrays and `JObject`.
No content returns the default value. Non-JSON content and JSON reader failures
select separate response-error paths. Other serializer exceptions propagate
and are not represented.

`response_action` maps 407 to a proxy-auth exception and accepts 2xx.
It preserves a decoded `VssException`. Otherwise a `TfsServiceError` header
takes precedence over a nonempty JSON error message, reason phrase or
generic HTTP error. See the [content gate](../sdk_content/README.md),
[failure handler](../vss_failure/README.md) and
[service error decoder](../service_error/README.md) for those inputs.
The booleans stand for results already produced by the SDK formatter and header
checks. This proof does not claim that arbitrary response bytes decode into
those values.

The pure functions do not model network outcomes, proxy implementation,
certificate validation, credential confidentiality, HTTP handler execution
order, buffer limits, cancellation races, HTTP framing, serialization details,
or runtime parsing of retry and throttle headers. Those boundaries must be
reviewed against the pinned SDK when replacing or refactoring transport code.
