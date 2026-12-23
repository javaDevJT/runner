# Resolving repository actions

[Source map](sources.tsv) · [Rattle](src/lib.rt) · [AnTT specification](specs/Lib.antt)

The runner prepares the job at depth zero and an already running composite
at depth one. Depth nine is allowed. The feature flag or the
`ACTIONS_BATCH_ACTION_RESOLUTION` environment value enables batch resolution.
In the legacy traversal groups resolve independently. The batch traversal
resolves each level before descending into its parent groups and retains a
case-sensitive dictionary of completed lookups for that preparation.

A registry action queues a separate container pull. A workspace `self` action
needs no remote lookup. With the self-repository feature, resolve the
`selfRepository` alias against the containing GitHub action's repository and
ref, inheriting the current pair for local parents and using workflow repository
and SHA at the root. An unresolved alias, an unsupported repository type or
missing GitHub name or ref fails preparation. Alias comparisons are
case-insensitive. The ordinary lookup key is ordinal `owner/repository@ref`.
Its first encounter chooses the path. `first_path` proves the first-match index
for every finite sequence of comparisons to one key. The combined request
retains group encounter order. A needed key missing from the response is fatal.

| Operation | Request |
| --- | --- |
| Legacy | ResolveActionDownloadInfo VSS resource, scope, hub and plan in the route, job ID in the query. Supply an ActionReferenceList of name, ref and path. No dependencies. |
| Run Service | Bearer POST to `/actions/build/{planId}/jobs/{jobId}/runnerresolve/actions` on the authority of `system.github.launch_endpoint`. The leading slash discards the base path. Use the system connection access token and accept JSON. |

ExecutionContext initializes `system.jobRequestType` from the acquired message.
A missing Launch endpoint or token leaves the client uninitialized. Trying to
resolve through that client raises an error. No request is made for an empty
set. Launch uses `actions` entries with `action`, `version`, and `path`.
Nonempty lockfile dependencies are sent in `actions_dependencies`.
The response dictionary preserves its keys and maps name, resolved name,
resolved SHA, version, tar and zip URLs, authentication token and expiry,
and optional package version and manifest digest. Mask the returned token.
When absent or empty, replace the authentication object with the job's
GitHub context token. Linux uses the tar URL.

The helpful-errors switch selects V2 on the same route. The
[response reader](../direct_reader/README.md) shows where the 401 check
precedes V1 and V2. V1 tries normal JSON decoding on every delivered
status. V2 decodes success normally, turns a decoded
422 into an unresolvable error (join the error messages with a period and
space, otherwise use the reason phrase), and treats 429 as nonretryable.
Other non-success responses raise a general exception. Failed decoding can
itself be a general exception. The caller preserves unresolvable errors and
wraps other exhausted or nonretryable failures. Cancellation bypasses this
handler. Three attempts are available, each independent of lower-level HTTP
retries. The delay is sampled in [10,000, 30,000) milliseconds unless
`_GITHUB_ACTION_DOWNLOAD_NO_BACKOFF` is nonempty. Timing and resolution
results feed job telemetry. Opaque request lists in `resolve` are the prepared
collections. Actual HTTP operations, parsing and template evaluation are
outside this pure model.
