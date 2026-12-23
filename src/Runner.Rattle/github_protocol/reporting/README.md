# Runner reporting protocol

This library records reporting decisions from `actions/runner` commit
`55f52e57985ab40b2bce0e5747564787525abaae`. The original sources were extracted
read-only under `upstream/src`. `sources.tsv` maps every public Rattle function
to its upstream implementation and behavioral obligation.

`src/lib.rt` is the reusable decision model, `specs/Lib.antt` states its exact
contracts, and `proofs/Lib.antt` checks boundary and cross-property facts. The
Bazel target sets `proved = True`. These functions make decisions. They do not
open sockets, upload files, or parse arbitrary runner payloads.

## Queue lifecycle

`JobServerQueue.Start` initializes the Actions websocket unless the queue is in
Results-service-only mode. It initializes Results only when the system VSS
connection contains a nonempty `AccessToken` and
`system.github.results_endpoint` is nonempty. In Results-only mode it also
passes a nonempty `FeedStreamUrl` from the system connection to Results. A
Results client in hybrid mode does not receive that live-feed URL. Its live
console path remains Actions websocket/REST. Upload telemetry is enabled only
when Results initialized and the queue is not Results-only
(`src/Runner.Common/JobServerQueue.cs:108-146`).

The queue owns independent live-console, legacy file, Results file, and
per-timeline queues. Normal polling uses 250 ms live-console delays for the
first 240 iterations, then 500 ms. Timeline updates poll every 500 ms. Both
file queues poll every second (`src/Runner.Common/JobServerQueue.cs:31-36,87-94,336-447,451-519,522-612,627-777`).
Each normal batch limit is checked after dequeueing and appending an item, so
the strict comparisons produce 501 console lines, 11 files, and 26 records per
timeline. `runOnce` disables those count limits.

Shutdown signals the worker loops, waits for all four to stop, then drains
live console, legacy files, Results files, and timelines in that order. It
disposes both reporting clients after the drains
(`src/Runner.Common/JobServerQueue.cs:187-235`). A final live-console drain
groups lines by step in first-seen step order and preserves line order within
each step. It posts at most 100 lines per batch. If a step has more than two
batches buffered, it sends only that step's last two batches (up to 200
lines). Each call uses the first line's optional line number as `StartLine`
and a 60 second cancellation timeout
(`src/Runner.Common/JobServerQueue.cs:346-446`).

Console admission rejects empty lines and checks `_webConsoleLineQueue.Count <
1024`. The live depth check applies only to this queue.
A line with `Length > 1024` is shortened to the first 1024 .NET string
characters plus `...`, making the stored text 1027 characters. The count
comparison is strict, so a line of exactly 1024 characters is not truncated
(`src/Runner.Common/JobServerQueue.cs:237-253`).

## Live console transport

The common feed body uses `TimelineRecordFeedLinesWrapper` with `Count`, `Value`
(the ordered strings), `StepId`, and optional `StartLine`. `Count` is the
number of lines. The record `LineNumber` values are not sent as a per-line
array. `StartLine` is omitted when absent
(`src/Sdk/DTWebApi/WebApi/TimelineRecordFeedLinesWrapper.cs:16-42`).

For Actions, a supplied `FeedStreamUrl` is rewritten from `https://` to
`wss://` and `http://` to `ws://`. The websocket uses `Authorization: Bearer
<AccessToken>` and a User-Agent header. Connection timeout is 30 seconds. The
JSON body is UTF-8 text split into websocket frames of at most 1024 bytes
(`src/Runner.Common/JobServer.cs:143-217,229-295`). If no token or feed URL is
available, or connection fails, the websocket is absent and the feed uses Task
REST. A failed websocket send also falls back to Task REST unless its
cancellation token has been cancelled. Reconnect waits are randomized from
100 through 500 ms.

`JobServer.ConnectAsync` tries the authenticated Actions connection at most
five times. A failed call with attempts remaining is followed by exponential
backoff configured with a 100 ms base, 3.2 second cap, and 100 ms minimum. On
hosted runners, its best-effort diagnostics query the Actions `_apis/health`
endpoint and `https://api.github.com`, carrying the remaining attempt count
in each query (`src/Runner.Common/JobServer.cs:61-141`).

JobServer counts feed calls. After more than five calls
have been attempted, it permanently closes the websocket for this job only if
`failedAttempts * 100 / totalAttempts > 50` using integer division
(`src/Runner.Common/JobServer.cs:50-57,238-282`). Three failures in six calls
keep the socket. Four in six disable it. The model takes the two counters as
32-bit bit patterns. It tests the sign of the attempted count, wraps the
scaled numerator modulo 2³² and checks the sign again before testing the
integer threshold of 51. At 21,474,837 failures the product is negative
under unchecked C# arithmetic. This edge case has its own proof.

In Results-only mode the queue calls `ResultsServer.AppendLiveConsoleFeedAsync`
instead. Results opens a websocket only with a token and nonempty live feed
URL. Initial connection attempts have 30 second timeouts and at most three
tries. It sends the same wrapper as 1024-byte text frames. A feed call shares
one failure count across its frames and stops sending after its third failed
`SendAsync`. A missed send returns `false`, clears the socket, and does not
fall back to Actions REST. When it gives up, it reinitializes the socket if a
connection failure timestamp exists and `DateTime.Now` is more than ten
minutes past it. The next feed call awaits that connection task
(`src/Runner.Common/ResultsServer.cs:167-285`). The queue
does not inspect the returned delivery boolean
(`src/Runner.Common/JobServerQueue.cs:404-438`).

The Actions Task REST feed call is a `POST` with resource ID
`858983e4-19bd-4c5e-864c-507b59b58b12`, API version 5.1.1, route values
`scopeIdentifier`, `hubName`, `planId`, `timelineId`, and `recordId`, and a
JSON `TimelineRecordFeedLinesWrapper` body
(`src/Sdk/DTWebApi/WebApi/TaskHttpClient.cs:54-115`,
`src/Sdk/DTGenerated/Generated/TaskHttpClientBase.cs:115-141`).

## Actions logs and attachments

`QueueFileUpload` records timeline ID, record ID, type, name, path, and
`deleteSource`. In normal polling each popped file is attempted sequentially.
Failures are logged and discarded. The queue does not put those files back.
During Results-only processing, the legacy Actions upload branch is skipped.
The method still reaches its success path and can delete the source when
`deleteSource` is set (`src/Runner.Common/JobServerQueue.cs:255-273,451-520,884-933`).

For a legacy log (`DistributedTask.Core.Log`), the runner creates a `TaskLog`
whose path is `logs\\{record-guid:D}`, appends the file stream, then queues a
timeline-record update containing only its `Log` field. Other legacy file
types become attachments with their original type and name
(`src/Runner.Common/JobServerQueue.cs:884-933`). `TaskLog` carries its ID,
location, optional path, line count, and timestamps
(`src/Sdk/DTWebApi/WebApi/TaskLogReference.cs:6-22`,
`src/Sdk/DTWebApi/WebApi/TaskLog.cs:7-54`). The attachment DTO carries type,
name, timeline ID, and record ID among its data members
(`src/Sdk/DTWebApi/WebApi/TaskAttachment.cs:8-94`).

The generated Task operations use API version 5.1.1. CreateLog is `POST`
resource `46f5667d-263a-4684-91b1-dff7fdcf64e2` with a JSON `TaskLog` body.
AppendLogContent is `POST` to the same resource with `logId` and an
`application/octet-stream` body. CreateAttachment is `PUT` resource
`7898f959-9cdf-4096-b29e-7f293031629e`, with timeline/record/type/name route
values and an `application/octet-stream` body. Timeline record updates use
`PATCH` resource `8893bc5b-35b2-4be7-83cb-99e683551db4` and a JSON collection
wrapper (`src/Sdk/DTGenerated/Generated/TaskHttpClientBase.cs:75-100,153-208,220-242`,
`src/Sdk/DTWebApi/WebApi/TaskHttpClient.cs:134-150`).

## Results file uploads

The Results file queue selects these operations by attachment type and record
identity (`src/Sdk/DTWebApi/WebApi/TaskAttachment.cs:96-111`,
`src/Runner.Common/JobServerQueue.cs:275-311,556-576,935-976`).

| Type | Target |
|---|---|
| `Checks.Step.Summary` | Step summary |
| `Results.Core.DiagnosticLog` | Job diagnostic log |
| `Results.Core.Log` on the job record | Job log |
| `Results.Core.Log` on another record | Step log |
| Any other type | No Results upload branch |

The Results control plane uses relative Twirp paths against the configured
results endpoint (`src/Sdk/WebApi/WebApi/ResultsHttpClient.cs:57-108,134-178,584-600,615-624`).

| Operation | Twirp method |
|---|---|
| Step summary signed URL | `twirp/results.services.receiver.Receiver/GetStepSummarySignedBlobURL` |
| Step summary metadata | `twirp/results.services.receiver.Receiver/CreateStepSummaryMetadata` |
| Step log signed URL | `twirp/results.services.receiver.Receiver/GetStepLogsSignedBlobURL` |
| Step log metadata | `twirp/results.services.receiver.Receiver/CreateStepLogsMetadata` |
| Job log signed URL | `twirp/results.services.receiver.Receiver/GetJobLogsSignedBlobURL` |
| Job log metadata | `twirp/results.services.receiver.Receiver/CreateJobLogsMetadata` |
| Diagnostic logs signed URL | `twirp/results.services.receiver.Receiver/GetJobDiagLogsSignedBlobURL` |
| Workflow step updates | `twirp/github.actions.results.api.v1.WorkflowStepUpdateService/WorkflowStepsUpdate` |

Signed-URL and metadata calls are `POST` JSON requests with
`Authorization: Bearer <system AccessToken>` and `Accept: application/json`.
The Results contract DTOs use snake_case JSON names
(`src/Sdk/WebApi/WebApi/ResultsHttpClient.cs:38-55,111-132`,
`src/Sdk/WebApi/WebApi/Contracts.cs:8-213`). A step summary URL request carries
`workflow_job_run_backend_id`, `workflow_run_backend_id`, and
`step_backend_id`. Step logs carry the same IDs. Job and diagnostic log URL
requests carry job and workflow IDs. Signed responses supply the URL and
`blob_storage_type`. Summaries also include `soft_size_limit`. Step-log
responses contain a soft limit too, but the upload method does not check it.

Summary size equal to `soft_size_limit` is accepted. A larger file fails
before upload. A summary uploads as one block, then posts metadata with the
same three backend IDs, byte `size`, and invariant UTC `uploaded_at` formatted
`yyyy-MM-dd'T'HH:mm:ss.fffK` (`src/Sdk/WebApi/WebApi/ResultsHttpClient.cs:398-422`,
`src/Sdk/WebApi/WebApi/Contracts.cs:32-46`,
`src/Sdk/WebApi/WebApi/ResultsHttpClient.cs:613-624`).

For step and job logs, `firstBlock && finalize` selects one block-blob upload.
For every other combination, create an append blob when `firstBlock` is
true, append bytes and seal the blob when `finalize` is true. The block upload carries
`Content-Type: text/plain`. An append-blob creation request carries that header
when `firstBlock` is true, while append-content requests do not add it.
Completion metadata is sent only after a final block and carries workflow/job
IDs, optional step ID, line count, and upload timestamp. Diagnostic logs use
`firstBlock=true, finalize=true` and the block path, with no metadata completion call
(`src/Sdk/WebApi/WebApi/ResultsHttpClient.cs:424-513`).

When `useSdk` is true and the signed response selects Azure blob storage, the
Azure SDK receives the SAS query as an `AzureSasCredential`, with three
retries and a 30 second network timeout. Otherwise the runner sends raw HTTP
`PUT` requests to the signed URL. Azure block requests set
`x-ms-blob-type: BlockBlob`. Append creation sets `x-ms-blob-type: AppendBlob`
and zero content length. Append uploads use `&comp=appendblock`, adding
`&seal=true` for the final HTTP block and `x-ms-blob-sealed` for Azure. The
SDK path uses `If-None-Match: *` when creating block or append blobs
(`src/Sdk/WebApi/WebApi/ResultsHttpClient.cs:181-224,226-394,626-635`). The
Results client uses a raw HTTP handler with `NoOpCredentials`. Control-plane
POSTs explicitly carry the system token as Bearer auth, while blob uploads use
the returned signed URL (the SDK parses its SAS query into
`AzureSasCredential`) (`src/Runner.Common/ResultsServer.cs:68-85`,
`src/Sdk/WebApi/WebApi/ResultsHttpClient.cs:181-224`).

Results upload source files are deleted only on a successful upload path when
`deleteSource` is true. When the queue is
asked to enqueue Results after its client is already uninitialized, it skips
the upload and best-effort deletes the source immediately if requested. A
client disabled after files were already queued causes later upload helpers to
return early, leaving those files in place
(`src/Runner.Common/JobServerQueue.cs:275-293,979-1007`).

## Timeline batching, merge, retry, and step delivery

Timeline records are queued per timeline. Normal drains take up to 26 from
each. Buffered failures are prepended before newly dequeued records, then
records with the same ID are merged in iteration order
(`src/Runner.Common/JobServerQueue.cs:627-670`). The later non-null scalar
values replace earlier values for current operation, details, finish/start
time, log, name, ref name, percent, record type, result/result code, state,
worker name, and background control metadata. Error/warning/notice counters
replace only when positive. A nonempty issue list replaces the previous issue
list. Variables are merged per key and incoming values replace the matching
key. Background state can be set true by a later record but a false value does
not clear it (`src/Runner.Common/JobServerQueue.cs:779-881`).

Before an Actions update, new detail timelines are created once per timeline
ID. `TimelineExistsException` is treated as success. Other creation exceptions
are logged and do not stop the current update. The merged batch goes to
Actions first unless Results-only, and then to Results if its client remains
initialized. An Actions update exception buffers the merged records. A
Results update exception increments the Results exception counter but is
caught separately. It does not buffer the timeline batch. Successful
processing removes buffered records and signals the first job-record state
update (`src/Runner.Common/JobServerQueue.cs:672-743`).

At shutdown, timeline draining may loop again when it created a subtimeline
during that pass. It throws only when a main-timeline Actions update failed
and the still-buffered main-timeline records include variables. Other timeline
update failures are best effort (`src/Runner.Common/JobServerQueue.cs:747-777`).

Results step updates select records whose `RecordType` is exactly `Task` with
ordinal case-sensitive comparison. They group by `ParentId`. Each request
contains `workflow_run_backend_id`, `workflow_job_run_backend_id`, an
incrementing `change_order` beginning at one, and `steps`
(`src/Sdk/WebApi/WebApi/ResultsHttpClient.cs:584-600`). Each step carries
`external_id` (record GUID), `number` (order, default zero), `name`, status,
optional start/completion timestamps, conclusion, and background metadata.
Timestamps use the invariant UTC format above. The wire `Status` values are
Unknown=0, InProgress=3, Pending=5, Completed=6. `Conclusion` values are
Unknown=0, Success=2, Failure=3, Cancelled=4, Skipped=7
(`src/Sdk/WebApi/WebApi/ResultsHttpClient.cs:515-582`,
`src/Sdk/WebApi/WebApi/Contracts.cs:152-207`). Timeline states Pending,
InProgress, and Completed map directly. Delayed and unknown states map to
Unknown. A null state is first converted with `GetValueOrDefault`, so the
enum's zero/default value is Pending. Succeeded and SucceededWithIssues both map to Success. Canceled,
Skipped, and Failed map directly. Absent or other results map to Unknown.
This package starts from the timeline records already queued by execution.
Construction of those fields and step outputs is owned by the execution
context layer.

## Failure policies and limits

* Live console and legacy file failures are best effort. Console batches and
  files are already dequeued when attempted, so they are not requeued. The
  Actions websocket has its own reconnect/fallback policy described above.
* Results file upload failures are caught and not requeued. Each exception
  increments a shared counter. In hybrid mode the fourth exception disables
  further Results calls and queues a warning issue on the job timeline. In
  Results-only mode the counter still increases but does not disable the
  client (`src/Runner.Common/JobServerQueue.cs:578-625,708-719`).
* Timeline Actions failures are buffered and retried on later 500 ms queue
  iterations. A Results timeline-update failure is counted toward the same
  disable threshold, but does not re-buffer a successfully Actions-updated
  batch.
* Upload helpers are sequential per queue. The Results Azure SDK retries up
  to three times at 30 seconds per network timeout. The Results receiver HTTP
  retry handler is present only when `VssUtil.GetHttpRequestSettings(null)`
  returns a positive `MaxRetryRequest`. That value comes from SDK settings (`src/Runner.Common/ResultsServer.cs:68-85`).

The model ends at the reporting queue drain and the Results step update
conversion. It does not cover JobRunner dispatch, job completion, or how the
execution context creates timeline outcomes and outputs. The native production
wiring and transport implementation remain separate from this proved
specification.
