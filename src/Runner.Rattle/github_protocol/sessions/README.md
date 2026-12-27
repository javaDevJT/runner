# Runner session protocol decisions

This package specifies Linux x64 listener and runner decisions from
`actions/runner` commit `55f52e57985ab40b2bce0e5747564787525abaae`.
Source references below are paths relative to that upstream checkout's
`src/` directory. The [source guard](../check.py) reads those files as data.

[`src/lib.rt`](src/lib.rt) contains pure total decisions over normalized inputs.
[`specs/Lib.antt`](specs/Lib.antt) gives each public function its contract, and
[`sources.tsv`](sources.tsv) maps every public function to source ranges and a
behavioral obligation. The explicit cross-property proofs are in
[`proofs/Lib.antt`](proofs/Lib.antt).

## Listener selection, migration and session creation

`Runner.RunAsync` selects `BrokerMessageListener` exactly when `UseV2Flow` is
true. Otherwise it asks the service locator for the legacy `MessageListener`
(`Runner.Listener/Runner.cs:393-404`). Legacy session setup loads credentials
with V2 authorization disabled (`Runner.Listener/MessageListener.cs:77-108`).
The broker listener requires `ServerUrlV2` before entering the retry loop,
loads credentials with V2 authorization, and connects there. It opens a legacy
runner-server connection only if `ServerUrl` is nonempty and differs from
`ServerUrlV2` ignoring case
(`Runner.Listener/BrokerMessageListener.cs:85-130`).

Both listeners create a `TaskAgentSession` with owner name from the machine
name and process ID, plus an agent reference containing configured ID and name,
runner package version and runtime OS description. Broker creation sets
`BrokerSession=true`. Legacy leaves it false/default
(`Runner.Listener/MessageListener.cs:87-97`,
`Runner.Listener/BrokerMessageListener.cs:98-110`). On success the returned
session supplies `SessionId`, optional `EncryptionKey`,
`UseFipsEncryption`, and optional `BrokerMigrationMessage`
(`Sdk/DTWebApi/WebApi/TaskAgentSession.cs:29-95`).

At startup, `Runner.RunAsync` tries `.runner_migrated` settings first. Success
keeps the migrated configuration. On failure or exception it returns to
original settings unless this is a hosted broker runner. For that case conflict
returns the session-conflict exit and other failure returns the terminated-error
exit (`Runner.Listener/Runner.cs:428-504`). The broker listener caps migrated
settings retries at three for non-conflict failures. Session conflicts are
excluded from that cap and follow the ordinary four-minute conflict policy
(`Runner.Listener/BrokerMessageListener.cs:173-187`).

Creation retry classification in both listeners uses a 30-second interval.
The conflict counter stops after the eighth conflict (4 minutes). A server-time
OAuth error stops after 60 attempts (30 minutes). Agent missing, pool missing,
access denied and unauthorized fail. Broker `InvalidOperationException` fails.
Legacy OAuth errors fail unless their error is `server_error`. Other
exceptions retry. An OAuth `invalid_client` result is also checked as a deleted
registration and fails. Cancellation and typed access-token expiry are
re-thrown. Creation marks the access token revoked on expiry. With auth
migration enabled, broker creation skips the ordinary exception classifier,
defers auth migration for 60 minutes and retries, except cancellation, token
expiry, and the migrated-settings retry cap
(`Runner.Listener/MessageListener.cs:136-190,518-583`,
`Runner.Listener/BrokerMessageListener.cs:157-236,467-537`).

## Wire formats and broker errors

The VSS JSON formatter uses camel-case property names
(`Sdk/WebApi/WebApi/VssJsonMediaTypeFormatter.cs:80-110`). The session body
therefore has `ownerName`, `agent`, and `brokerSession`. The nested agent fields
set by the listeners are `id`, `name`, `version`, and `osDescription`.
`TaskAgentMessage` fields are `messageId`, `messageType`, `body`, and optional
`iv` (`Sdk/DTWebApi/WebApi/TaskAgentMessage.cs:19-58`).

| Operation | Legacy message-task-agent client | Broker client |
|---|---|---|
| Create session | `POST`, location `134e239e-2df3-4794-a6f6-24f1f19ec8dc`, route `poolId`, API `5.1-preview.1`. VSS JSON `TaskAgentSession` body (`Sdk/DTGenerated/Generated/TaskAgentHttpClientBase.cs:744-763`). | `POST` relative `session`. VSS JSON `TaskAgentSession` body (`Sdk/WebApi/WebApi/BrokerHttpClient.cs:139-168`). |
| Poll | `GET`, location `c3a054f6-7a8a-49c0-944e-3a8e5d7adfd7`, route `poolId`, API `6.0-preview.1`. `sessionId` is always sent. Optional query keys are `lastMessageId`, `status`, `runnerVersion`, `os`, `architecture`, and `disableUpdate`. A non-null `disableUpdate` is lower-case `true` or `false` (`Sdk/DTGenerated/Generated/TaskAgentHttpClientBase.cs:458-511`). | `GET` relative `message`. Optional query keys are `sessionId`, `status`, `runnerVersion`, `os`, `architecture`, and `disableUpdate`. There is no `lastMessageId` parameter (`Sdk/WebApi/WebApi/BrokerHttpClient.cs:60-109`). |
| Delete session | `DELETE`, session location above, route `poolId` and `sessionId`, API `5.1-preview.1` (`Sdk/DTGenerated/Generated/TaskAgentHttpClientBase.cs:773-793`). | `DELETE` relative `session`, query key `sessionId` (`Sdk/WebApi/WebApi/BrokerHttpClient.cs:191-213`). |
| Delete message | `DELETE`, message location above, route `poolId` and `messageId`, query key `sessionId`, API `5.1-preview.1` (`Sdk/DTGenerated/Generated/TaskAgentHttpClientBase.cs:420-445`). | Listener method is a no-op. Broker runner-request acknowledgement is separate (`Runner.Listener/BrokerMessageListener.cs:428-431`). |
| Acknowledge runner request | Not used for the normal legacy task-agent message path. | `POST` relative `acknowledge`. Optional query keys `sessionId`, `status`, `runnerVersion`, `os`, `architecture`. JSON body contains `runnerRequestId`. BrokerServer does not retry this call (`Sdk/WebApi/WebApi/BrokerHttpClient.cs:215-283`, `Runner.Common/BrokerServer.cs:84-90`). |

Legacy polling always sends the current status, runner version, OS,
architecture, and disable-update setting. Its nullable cursor is sent only when
present. Broker polling sends status, version, platform and update fields, but
has no cursor (`Runner.Listener/MessageListener.cs:251-259`,
`Runner.Listener/BrokerMessageListener.cs:299-305`). Status values serialize as
`Offline`, `Online`, or `Busy` (`Sdk/DTWebApi/WebApi/TaskAgentStatus.cs:5-16`).

A migration message instructs the listener to change connections. Legacy polling decrypts the body
and recognizes message type `BrokerMigration`. Its data-contract field
`BrokerBaseUrl` is serialized as `brokerBaseUrl`. The listener loads V2
credentials, calls `UpdateConnectionIfNeeded`, then forces another connection
only if auth migration requested credential refresh and a broker URL exists.
The following broker poll carries the current status/version/platform/update
fields and no legacy cursor (`Runner.Listener/MessageListener.cs:261-289`,
`Sdk/DTWebApi/WebApi/BrokerMigrationMessage.cs:14-37`,
`Runner.Common/BrokerServer.cs:210-227`). On an auth-migration event both
listeners set a refresh flag. Broker mode reloads V2 credentials and reconnects
before polling (`Runner.Listener/MessageListener.cs:585-589`,
`Runner.Listener/BrokerMessageListener.cs:539-549,292-305`).

Broker error JSON fields are `source`, `errorKind`, `statusCode`, and
`errorMessage` (`Sdk/RSWebApi/Contracts/BrokerError.cs:6-19`).
`BrokerHttpClient.TryParseErrorBody` accepts a body only when `source` is
exactly `actions-broker-listener`. Poll and acknowledge mapping then switches
on exact `errorKind` strings (`Sdk/WebApi/WebApi/BrokerHttpClient.cs:116-136,
271-305`, `Sdk/RSWebApi/Contracts/BrokerErrorKind.cs:6-13`). GET maps
`RunnerNotFound`, `RunnerVersionTooOld` (to `AccessDeniedException` with
`ErrorCode=1`), `HostedRunnerDeprovisioned`, and `RunnerSessionInvalid` (to
session expired). Acknowledge maps `AcknowledgeJobNotFound` and `RunnerNotFound`.
Other/unparsed error bodies remain generic. Create-session 403 and 409 are
classified from the HTTP response status. The broker
body's `statusCode` is not treated as the raw response status by these routing
functions. Typed access-token expiry is separate from all broker error kinds.
Broker create sets the revoked-token flag when that exception is thrown, but
broker poll does not. Legacy create and poll both set it
(`Runner.Listener/BrokerMessageListener.cs:162-166,324-327`,
`Runner.Listener/MessageListener.cs:141-145,308-313`).

The separate WebSocket probe uses the full `.sock` URL supplied by run-service
as `Client.BaseAddress` and the same authenticated HTTP client. The handshake
shown has no query keys or JSON body. The probe counts received messages,
echoes text byte-for-byte and reconnects after socket failure with jitter. It is
not the ordinary listener `GET message` loop
(`Sdk/WebApi/WebApi/BrokerHttpClient.cs:170-188`,
`Runner.Common/BrokerServer.cs:92-185`).

## Poll state, expiry and cleanup

Legacy polling passes nullable `_lastMessageId`, status, version, platform and
`DisableUpdate` to the generated client. A regular decrypted message commits
its ID. A null result leaves the prior ID unchanged. For a `BrokerMigration`
message, the redirected broker result replaces the candidate. If broker polling
returns null, the prior legacy ID stays in place. The migration message's ID is
not committed (`Runner.Listener/MessageListener.cs:251-289`). Broker polling
has no last-message state (`Runner.Listener/BrokerMessageListener.cs:278-312`).

`OnJobStatus` stores the new status and cancels the linked token source.
Both normal polls observe that token. The redirected broker call in a legacy
session uses the outer token directly (`Runner.Listener/MessageListener.cs:277-283`).
A local status change leaves that call running. Local cancellation restarts
polling with the new status. Caller cancellation throws. A non-null response
clears the consecutive-error counter. Retry errors
1-5 use random 15-30 second delays. Later errors use 30-60 seconds. Broker
polling throws on the tenth consecutive listener error. Legacy polling has no
such cap. Legacy empty responses add a 15-30 second delay after response 50
until the 30-minute heartbeat resets the empty count. Broker empty responses do
not add that delay (`Runner.Listener/MessageListener.cs:218-229,350-412`,
`Runner.Listener/BrokerMessageListener.cs:361-417`).

For expired session, outside auth migration the listener recreates the session
only when `SkipSessionRecover` is false. A successful recreation resumes
polling. Otherwise expiry is non-retriable. During auth migration it skips
recreation and the general catch retries. `BrokerServer` has an additional GET
retry layer and does not retry access denied, unauthorized, runner missing,
hosted deprovisioned, or expired-session exceptions
(`Runner.Listener/MessageListener.cs:336-357`,
`Runner.Listener/BrokerMessageListener.cs:347-358`,
`Runner.Common/BrokerServer.cs:230-238`).

Message decrypt is pass-through unless a session key, message, and nonempty IV
exist. A plain session AES key is used directly. An encrypted key is unwrapped
with the registration RSA key. FIPS uses OAEP-SHA256 and non-FIPS uses
OAEP-SHA1. The body is base64-decoded, AES-decrypted, and decoded as UTF-8
before dispatch (`Runner.Listener/MessageListener.cs:456-497`). This package
specifies the branch and handoff choice. The cryptographic implementation is external.

Runner teardown suppresses session deletion for hosted shutdown and the
registration-not-found cleanup path. Otherwise a listener deletes only a
present session with a nonempty ID, and skips deletion if the access token was
revoked. Session deletion has a 30-second token. Legacy message deletion uses
message ID plus session ID and a 30-second token. Broker `DeleteMessageAsync`
does nothing (`Runner.Listener/Runner.cs:801-807,841-866,878-891`,
`Runner.Listener/MessageListener.cs:195-215,420-432`,
`Runner.Listener/BrokerMessageListener.cs:241-260,428-431`).

## Dispatcher and update admission boundary

Runner subscribes to job-status changes, handles update and job messages, then
calls `JobDispatcher.Run`. A job body reaches the dispatcher only if it is a
job request and neither an auto-update nor an already-received run-once job
blocks admission. A blocked job message is retained from deletion. The run-once
latch is set after the dispatch call. The distinct `JobDispatcher.Busy` check
gates a pending configuration-triggered session restart. It is not this job
admission check (`Runner.Listener/Runner.cs:526-541,679-708,779-787`).

`AgentRefresh` starts `ISelfUpdater`. Broker `RunnerRefresh` starts
`ISelfUpdaterV2`. A second update message is consumed without starting another
updater. On completion the runner exits with `RunnerUpdating` or
`RunOnceRunnerUpdating` only if an update was available. Otherwise it resumes
listening. Updater internals are outside this package
(`Runner.Listener/Runner.cs:549-620,626-678`).

`RunnerRefreshConfigMessage` schedules a restart only for case-insensitive
`ConfigType == "runner"`. The polling loop restarts when `JobDispatcher.Busy`
becomes false. Cancel messages always call dispatcher cancel. Deletion is
skipped for a cancel message only when update/run-once admission blocks and no
job was cancelled. Hosted shutdown skips message and session deletion. Other
non-retained non-null messages reach the outer `finally` delete hook
(`Runner.Listener/Runner.cs:790-835,851-866`).

Broker runner-request references carry `id`, `runner_request_id`,
`should_acknowledge`, `run_service_url`, and `billing_owner_id`
(`Runner.Listener/RunnerJobRequestRef.cs:5-22`). When admitted, the runner
acknowledges first if the flag is true, then reaches job acquisition and
dispatcher handoff. Acknowledge uses a five-second timeout linked to the
caller's cancellation token. Errors are best effort except
`AcknowledgeJobNotFound` on an ephemeral runner, which exits successfully
(`Runner.Listener/BrokerMessageListener.cs:433-445`,
`Runner.Listener/Runner.cs:710-728`).
Job acquisition HTTP/error-source handling and dispatch internals belong to the
`jobs` package. This package stops at that handoff
(`Runner.Listener/Runner.cs:699-780`).

## Proof properties and limits

The explicit general proofs in `proofs/Lib.antt` establish that an admitted
acknowledgment implies admitted job dispatch. A retained job cannot be deleted
by outer message cleanup. Broker polls do not carry a legacy cursor.
`SkipSessionRecover` prevents expired-session recovery, and outer session-delete
suppression dominates an otherwise valid live session. Every public decision
function also has an exact AnTT contract in `specs/Lib.antt`.

The package specifies control flow and wire-field choices. It does not
implement HTTP, OAuth, decryption, random retry timing, generated-client route
resolution, WebSocket probing, worker execution, job acquisition, or updater
internals. The WebSocket source refs describe a separate authenticated probe,
not the normal listener poll loop.
