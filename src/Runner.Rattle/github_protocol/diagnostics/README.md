# Diagnostics and debugger transport

[Source map](sources.tsv) · [Rattle](src/lib.rt) · [AnTT specification](specs/Lib.antt)

This package models the finite decisions in the pinned Linux x64 runner's listener network checks, Worker connectivity checks, broker WebSocket probe, and DAP debugger transport. It includes the Listener `GitCheck` command because it is a diagnostic check. It does not model the action checkout or plugin Git handoff. `Runner.Common.JobNotification`, VSock, and session/job broker protocol are covered elsewhere.

## Listener checks

`InternetCheck` concurrently checks DNS and ping for `https://api.github.com`, then makes an anonymous HTTPS GET that must be successful and contain `X-GitHub-Request-Id`. DNS passes when resolution returns without throwing, even if the address list is empty. Ping passes only for `IPStatus.Success`. `ActionsCheck` aggregates its parallel `CheckResult.Pass` values the same way and creates 16 probes for GitHub.com or 13 for GHES. Both run DNS, ping and HTTPS GET checks against the GitHub API, codeload, token service and pipelines service. The pipelines service also gets a POST. GitHub.com adds the three Results Receiver checks. GitHub GETs expect `X-GitHub-Request-Id`. Actions service requests expect `x-vss-e2eid`. Hosted endpoints are `vstoken.actions.githubusercontent.com/_apis/health`, `pipelines.actions.githubusercontent.com/_apis/health`, and `results-receiver.actions.githubusercontent.com/health`. GHES uses `/api/v3`, `/_services/vstoken/_apis/health`, and `/_services/pipelines/_apis/health`. There is no Results Receiver check there.

The .NET HTTP checks use the runner HTTP handler, user-agent values, and an optional `Authorization: token <PAT>` header. GET passes only if the HTTP status is successful and the expected response header exists. POST sends an empty JSON object (`{}`) and passes based on the expected header alone, even when the HTTP status is not successful. Exceptions fail the probe. The checks retain response status, headers, body, and HTTP/TLS event logs. They do not set `CheckResult.SslError`. The special certificate recovery path belongs to Node and Git checks.

## Node and Git diagnostics

`NodeJsCheck` forms the GitHub API URL (hosted API host or GHES `/api/v3`), passes hostname, port, path, PAT, and proxy configuration to `makeWebRequest.js`, and marks the check passed when the process completes without throwing. With a proxy, the helper sends an HTTP `CONNECT hostname:port`, optionally with Basic proxy authorization, requires status 200, then makes the HTTPS GET through the returned socket. Without a proxy, it makes a direct HTTPS GET. Both request paths send `User-Agent: GitHubActionsRunnerCheck/1.0` and `Authorization: token <PAT>`. The helper prints response status, headers, and body. It does not reject an HTTP error status. Its request error callbacks print errors without setting a failing exit code, so a printed HTTP or transport error is not necessarily a failed C# check.

`downloadCert.js` uses the same proxy CONNECT shape but disables Node TLS verification while capturing the peer certificate and its issuer chain, suppressing duplicate fingerprints, and writing `download_ca_cert.pem` in the child working directory. In the direct branch, the source calls `socket.getPeerCertificate(true)` although no `socket` is declared in that branch. This may throw before writing the file. The proxy branch uses the socket supplied by the CONNECT event. The C# wrappers flag Node SSL errors only when a child exception contains `UNABLE_TO_VERIFY_LEAF_SIGNATURE`, `UNABLE_TO_GET_ISSUER_CERT_LOCALLY`, or `SELF_SIGNED_CERT_IN_CHAIN`. If SSL recovery is selected, both Node and Git try certificate download and then a recheck when download succeeds, but `RunCheck` still returns the first check's pass value.

The Listener Git diagnostic runs `git ls-remote --exit-code https://gh:<PAT>@<host>/actions/checkout HEAD`, enables Git trace and curl verbose logging, and selects the configured proxy with `-c http.proxy=...`. Missing Git or a throwing process fails. Its SSL classifier looks for `SSL Certificate problem` in process output, case-insensitively. This is only the diagnostic's reachability and certificate check.

## Worker connectivity and service health

`JobExtension` uses `SystemVssConnection.Data` to choose the checks. `ConnectivityChecks` performs one GET per listed URL with a five-second timeout and no Authorization header. `ConnectivityAndDNSChecks` also resolves each URL with a five-second linked timeout. The optional `RunnerServiceConnectivityTest` JSON polls nonempty endpoint key/value pairs using the system connection's access token as `Authorization: Bearer <token>`. Its interval is clamped to at least ten seconds. Worker connectivity records GitHub or VSS request IDs, request durations, resolved addresses, and status text. HTTP responses are recorded as `http_<status>`. Timeouts and cancellation become `http_timeout` and `http_canceled`. DNS status strings use `dns_timeout`, `dns_canceled`, or `dns_<exception message>`. In the service test, `HasFailure` is sticky and is set for any status other than the literal `OK` or `canceled`. Because `CheckConnectivity` writes `http_*`, even an HTTP response can set this flag. These probes are telemetry and do not gate action execution.

When `JobServer.ConnectAsync` retries a hosted connection, it invokes best-effort health GETs while failed attempts remain. They target the configured authority's `/_apis/health?_internalRunnerAttemptsLeft=N` and `https://api.github.com?_internalRunnerAttemptsLeft=N`, with runner user-agent values and no PAT. Failures are logged and do not replace or abort the connection retry.

When the service supplies `RunnerBrokerWebSocketProbeUrl`, `JobExtension` builds the system VSS credential from the job message and asks `BrokerServer` to connect to the supplied broker URL. The SDK operation and authentication handshake are external to this model. Once connected, the probe receives until cancellation or socket closure, increments `PingsReceived` for every non-close frame, echoes text frames with their message type and final-fragment flag, and only counts binary frames. It records unique error messages and reconnects after a connect failure or receive error, using a random delay from 10 to 300 seconds after connect failure. It records close reasons and duration. `JobExtension` catches setup errors into `Connected=false` and an error list, then submits `broker_websocket_telemetry:<json>` at job finalization.

## DAP tunnel and wire framing

An enabled debugger requires a tunnel ID, cluster ID, host token, and a port from 1024 through 65535. `DapDebugger` binds a loopback TCP listener. With the WebSocket bridge enabled it binds an ephemeral internal DAP port and starts a loopback bridge on the configured tunnel port to that port. With the bridge skipped it binds the configured port directly. With the relay enabled it connects through the Dev Tunnel SDK using the host token as the host scope, the configured port, a `tunnel` authentication header, redirects disabled, and a default 30-second connect timeout. The relay and SDK protocol details are not proved here. A transient status change is ignored. An unexpected settled `Disconnected` status records a debugger tunnel infrastructure failure once and unblocks the ready and command waits. Shutdown disconnects are ignored.

The [bridge](../dap_route/README.md) accepts a recognized frame prefix
or an HTTP upgrade beginning with the exact bytes `GET `. The request
line needs at least three fields, including empty ones, when split on
spaces. It has no protocol version check. The [header reader](../dap_headers/README.md)
tests the dictionary size before each read. At most 63 distinct names
can be followed by the required terminating read. Repeated names share
one entry. The handshake has a ten-second timeout.

The [upgrade test](../dap_upgrade/README.md) requires an Upgrade token
in Connection, a websocket token in Upgrade, version 13 and a key that
decodes to 16 bytes. Malformed requests or keys can yield 400. Failure
of the version check selects 426. A valid HTTP path receives 101 with
the host-computed accept value. Incoming WebSocket text and binary
payloads become `Content-Length: N\r\n\r\n<body>` on the debugger TCP
stream. Outgoing frames lose their header and become WebSocket text.
Inbound WebSocket messages over 10 MiB close with `MessageTooBig`.
The [DAP frame parser](../dap_frames/README.md) waits for a complete
body and tears down on a missing or unparseable length.

DAP requests and responses are JSON with `Content-Length` byte framing. Each response has type `response` and copies the request's `seq` to `request_seq` and the command name to `command`. `success` is true for successful handlers and false for errors or unsupported requests, with `message` set only on failure. `initialize` responds successfully and emits `initialized`. `configurationDone` marks the session ready and sends the welcome output. `disconnect` marks it terminated and releases a blocked step. `stepIn`, `stepOut`, `stepBack`, `reverseContinue`, `pause`, and unknown commands explicitly return failure. Other handlers can return failure when parsing or state checks fail, so the model classifies them as handlers instead of promising success. Initialization advertises `configurationDone`, evaluate-for-hover, and completions. Every other declared capability is false.

## Proof boundary

The Rattle functions and AnTT contracts cover endpoint probe counts, probe result decisions, proxy branch selection, certificate retry selection and the returned first result, Worker status tags and sticky failure logic, retry gates, broker event actions, tunnel failure gating, HTTP Upgrade status selection, DAP frame completeness, DAP command dispatch categories, and advertised capabilities. The package does not perform DNS, ICMP, HTTP, TLS, process execution, Git, file writes, WebSocket or Dev Tunnel operations. It does not prove URI parsing, header serialization, proxy behavior, SDK authentication or reconnect implementation, JSON decoding, exception text, secret masking, scheduling, telemetry storage, TCP byte parsing, or actual network outcomes. `sources.tsv` cites the original behavior. No C# or Node source was built or executed.
