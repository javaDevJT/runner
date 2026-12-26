# Worker connectivity telemetry

The [probe model](src/lib.rt) begins with one configured job. Its
[anchors](sources.tsv) follow the original worker from initialization
to telemetry drain. No probe is issued by this package.

| Input | Check | Job credential |
| --- | --- | --- |
| `SystemVssConnection.Data.ConnectivityChecks` | One GET per list item, five seconds | Omitted |
| `SystemVssConnection.Data.ConnectivityAndDNSChecks` | Resolve the host, then GET with the same five-second budget | Omitted |
| `system.runner.serviceconnectivitycheckinput` | GET each named endpoint with the supplied timeout, repeat after at least ten seconds | Bearer only for a nonempty access token |
| `system.runner.brokerwebsocketprobeurl` | Probe the supplied socket endpoint until cancellation | System connection credential, after VSS validation |

The two lists resolve to the same [route](../routes/README.md) as a
recurring request. The authorization proof checks all three at once
against the [header selector](../headers/README.md). Even if a job token
is available, the list requests pass an empty token. The caller
validates the job connection before opening a broker socket. These
rules describe the credential selected by the reference worker.
They do not authorize contacting arbitrary destinations.

The repeating test ignores empty names and addresses. Its input and
result dictionaries start empty and use ordinal case-insensitive keys.
The service loop uses the signed interval even when the configured
timeout is shorter. A malformed document produces general telemetry,
whereas JSON null starts no check. The loop examines cancellation at
the start of each pass and during the wait. A per-endpoint exception
adds a diagnostic line and preserves the previous failure flag.

The first value of `x-github-request-id` takes priority over the first
value of `x-vss-e2eid`. A canceled operation checks the job token
before its timeout token. The host supplies the exception category,
first header values, .NET status name, elapsed time and compact JSON.
The model names each of the eight implicit JSON members of `CheckResult`.

**The original failure flag has a surprising result.** The service
compares the returned status against `OK` and `canceled`. The HTTP
helper has already prepended `http_` to both names. The `sample`
postcondition proves that every returned sample sets `HasFailure`
for every previous state and every status suffix. The [examples](proofs/Lib.antt)
distinguish this behavior from the separate exception path.
