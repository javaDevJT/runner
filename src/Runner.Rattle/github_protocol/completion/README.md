# What GitHub receives at completion

[The source map](sources.tsv) ties each decision to the pinned upstream runner.
[The Rattle code](src/lib.rt) consumes decoded values. An opaque string for
a collection represents the complete supplied tree, preserving its order and
contents. `Some` means a non-null reference. Default-value serialization,
template evaluation, secret detection, actual clock reads and transport are
separate boundaries.

## Successful and failed jobs

Only one normal completion owner is selected by [jobs](../jobs/README.md).
The worker finalizes its record, sets the finish time to UTC now, sets completion
to 100 percent and marks it completed. A missing result becomes success.
On a legacy job the worker can warn about disabled updates and merges output
queue failure into the result. A Run Service job shuts the queue down with
failure propagation disabled. Canceled, skipped and abandoned results remain
sticky. A failure evaluating outputs or the environment URL is merged into the
job and fails the finalization step.

| Operation | Identifier and payload rules |
| --- | --- |
| `POST completejob` | Plan ID and job ID, conclusion, outputs, step results, annotations, environment URL, job telemetry, billing owner ID and infrastructure failure category. Initialized empty outputs, step results and annotation collections survive. Empty job telemetry becomes null. |
| `JobCompleted` plan event | Job ID and numeric request ID, result, outputs, complete actions environment, step telemetry and job telemetry. Uses the plan's scope, type and ID. |
| Finish agent request | Pool and request ID, empty GUID lock token, UTC finish time and result. No plan event payload. |

For the two worker reports the job telemetry sequence includes queue telemetry
and available file telemetry. The latter is read as UTF-8 and prefixed with
`Runner File Telemetry:\n`, then the runner attempts file deletion. File errors
are caught. Mask each message before projection. Run Service transmits the type
as text and the masked message. The event path keeps both native lists.
`run_body` and `plan_event` bind distinct fields and preserve opaque subtrees,
assuming callers have already prepared them this way.

Outputs use a case-insensitive dictionary. Empty values and values changed by
masking are skipped. Accepted values become nonsecret variable values. The
environment rule is different. On a successful string evaluation unchanged by
masking, replace the token, even if the value is empty. On rejection, leave the
original token in place. Only an actual string token supplies the Run Service
URL. This fact alone gives no guarantee that an original string was safe.

## Task records and annotations

* Each task appends a result, including composite children. Embedded creation
  reuses the parent's ID, name and order. A later name update can still change
  the name on a record. The task contributes its final record ID, state,
  conclusion, order, name, start and finish times, its own telemetry action,
  ref and type, and the background flag, control type and controlled step IDs.
  The annotation list starts empty. A continued failure has failed outcome and
  successful conclusion. Background outcome publication can be deferred.
* A nonembedded owner drains collected issues, publishes its record and
  completes its outstanding detail records. The collector is shared with
  embedded children when `RunService.FixEmbeddedIssues` is enabled. Only jobs
  with `SendJobLevelAnnotations` publish job-level annotations. The first
  nonempty category from a converted infrastructure issue wins.
* Mask before limiting the message to 4,096 UTF-16 units. Associate the
  record order when present, and the actual log line when logged. Up to ten
  errors, ten warnings and ten notices are retained per nonembedded record.
  Logging and the embedded collector operate independently of this cap.
* Omit an annotation unless the issue or fallback data supplies nonblank text.
  Keep the untrimmed message and title. A blank file means no path. Numbers
  use signed Int32 parsing. A missing start line, column or step defaults to
  zero. Missing ends default to their respective starts. With no path, zero
  start line and a nonzero log line, use the log line for **both** ends.
  Infrastructure defaults to false.
* Typed step telemetry is added once, even for embedded steps. Only
  nonembedded telemetry receives the result, paired timestamps, duration
  rounded up to whole seconds and ordinary error or warning issues capped
  at 256 UTF-16 units each. The loop stops **after** an append that brings
  the count to at least three. Direct Git diagnostics can already be
  present and can exceed that count. The Run Service step results are
  distinct from this legacy telemetry.

## Worker loss and cancellation

Worker exits 100 through 105 encode the six task results in order. Other
exits produce failure and a best-effort crash report. Legacy reporting tries
to read the job timeline, select the matching job record, increment errors,
append the issue, mark it failed and completed, and patch that record.
A case-insensitive `System.IO.IOException` in worker output also forces a
minimal failed plan event. The Run Service crash path forces failure with
the original plan, job and billing identifiers plus zero or one converted
exception annotation. Both helpers catch reporting failures.

If renewal wins the race, the listener uses abandoned. External cancellation
uses canceled. The kill watchdog can trigger best-effort recovery of legacy
paged logs. Strip the extension and split on underscores, removing empty
components. A page requires the timeline GUID, an existing record GUID and a
signed Int32 page number. Later entries replace duplicates. Create each
missing log, append numeric pages from one through the dictionary count,
delete each successfully appended file, then patch the records that needed
logs. A gap or failure can abort the remaining work. `recover_page` describes
the decision before each operation and assumes the dictionary has already
been constructed. It does not assert that an upload or cleanup succeeded.
