# Runner update and config refresh decisions

[Source map](sources.tsv) · [Rattle rules](src/lib.rt) · [AnTT specification](specs/Lib.antt)

The legacy listener refresh (`SelfUpdater`) gets a package before it starts
downloading. An empty target version asks for the top one `agent` package for
the configured runner platform, with a package token included. A supplied
target uses the exact package lookup, also with a token. Missing packages do
not update. The returned `PackageVersion` must be strictly newer than the
running version. Equal or older packages return `false`. This lookup shape
preserves compatibility with servers that omit the target version.

The broker refresh (`SelfUpdaterV2`) takes `target_version`, `download_url`,
`sha256_checksum` and `os` from `RunnerRefreshMessage` and passes them into the
download path. It does no package lookup or local version comparison. V1 uses
the package metadata URL, hash and token. V2 does not attach a package bearer
token. Both paths choose `.zip` when the platform starts with `win`. All other
platform strings choose `.tar.gz`. For Linux x64, that means a tar.gz archive.

Package downloads use up to three attempts. The first request has no retry
marker. Attempts two and three set `X-Is-Retry: 1`. V1 adds
`Authorization: Bearer <package token>` only for a nonempty token. The
download timeout defaults to 900 seconds and a parseable
`GITHUB_ACTIONS_RUNNER_DOWNLOAD_TIMEOUT` value overrides it. The
[attempt rules](../update_attempt/README.md) distinguish the URL-only
stream request from the copy and flush calls with the linked token. The
inner handler rethrows an `OperationCanceledException` if the caller's
token is signaled. An ordinary exception can still reach the retry path
after caller cancellation. There is no HTTP status class filter. After
three caught failures the helper returns no archive. The caller then
raises a task-cancelled exception and the outer updater returns `false`.

After a completed download, a nonempty supplied checksum is checked against
the computed SHA256 hex string with exact equality. An empty checksum skips
the check. A mismatch is terminal and is not another download attempt.
Extraction accepts `.zip` or `.tar.gz`. Tar extraction fails if `tar` is
missing or exits nonzero. The downloaded archive is removed best-effort.
Filesystem extraction, root copying, update-script generation and process
startup are effects represented by the caller. The [archive](../update_archive/README.md)
and [launch](../update_install/README.md) rules describe which operations
are attempted. A found [debug mock](../update_mock/README.md) skips the
download and checksum steps.

V1 reports progress through `UpdateAgentUpdateStateAsync(poolId, agentId,
currentState, trace)`. States are `Runner update in progress, do not shutdown
runner.`, `Downloading {version} runner`, `Waiting for current job finish
running.`, `Generate and execute update script.`, `Runner will exit shortly
for update, should be back online within 10 seconds.` and, in the `finally`
block, `Runner update process finished.` The call drains the queued trace and
sends entries joined with the platform newline. A successful report calls
`Clear` on the queue. A `VssResourceNotFoundException` from an older server
and every other report exception are ignored, so reporting does not stop the
update. Drained entries are not put back on failure. Any entries added while
the report is in flight are left in the queue because the failure path does
not explicitly clear it.

The [final report](../update_stages/README.md) also happens when no
package was found. V2 prints
progress locally and does not call this update-state endpoint. The VSS call is
a `PUT` to the update-state location with `poolId` and `agentId` in the route,
`currentState` and `updateTrace` in the query, and API version 5.1 preview.

## Config refresh

`RunnerConfigUpdater` first checks that the incoming qualified runner ID has
four nonempty slash-separated parts and that part four exactly matches the
local agent ID. It then uses a 30-second token and accepts normalized config
types `runner` or `credentials`. For the `pipelines` service, it calls
`RefreshRunnerConfigAsync(agentId, configType, base64Utf8Config)`. The provided
`configRefreshUrl` is not used in this path. `runner-admin` throws
`NotSupportedException`. Another service type and an unknown config type are
reported as invalid telemetry. An empty response means no change and skips
all writes.

The refresh operation is a `POST` to its VSS location with `agentId` and
`configType` in the route, API version 6.0 preview, and a JSON string body
containing the base64 UTF-8 config text. The [response reader](../vss_reader/README.md)
extracts the string from the collection envelope's `Value`. The
[production selection proof](../refresh_policy/README.md) checks when
that value reaches base64 decoding.

Runner settings are base64 encoded from the UTF-8 settings file. A nonempty
response must decode and parse as JSON, and its agent ID and name must both
match the current settings before it is saved as migrated settings. Credential
refresh also sends the base64 UTF-8 credentials file and supports only a
current OAuth scheme. The returned JSON must preserve the cached credential
scheme. When that cached scheme is OAuth, `clientId` and `authorizationUrl`
must also match. After saving, the presence of the `authorizationUrlV2` key
enables auth migration. If absent, migration is deferred for 365 days.
Decode, parse and identity failures do not save the response. Config refresh
telemetry uses `UpdateAgentUpdateStateAsync(poolId, agentId, "RefreshConfig",
telemetry, token)` with its own 30-second timeout. Telemetry exceptions are
swallowed.

## Update-disabled warning

The legacy `IJobServer` completion path in `JobRunner` calls the
[version check](../update_advice/README.md) only when local
`DisableUpdate` is true.
It requests the top five `agent` packages for the current platform without
package tokens and sorts them by descending version. If a job failed and any
package is newer than the current version, it warns that the failure may be
caused by an old runner. Otherwise, it warns about an old runner when more
than one returned package has the same major version and a greater minor
version. Duplicate rows count. The latest sorted package supplies the
version in the message. The runner logs errors from this check and
continues. Message acquisition also
passes `DisableUpdate` to the service. Update-message admission is modeled in
the listener package.

## Model boundary

The contracts model branch decisions after API replies have been decoded.
They treat package existence and strict version comparison, checksum equality,
config decoding and field equality as inputs. Actual VSS request construction,
JSON and base64 decoding, retry timers, filesystem work and process control
remain outside this package. `trace_after_report` specifies that only a
successful V1 update-state call explicitly clears the
queue, while both old-server and generic failures let the update continue.
