# Job acquisition and completion ownership

The [source map](sources.tsv) anchors these decisions to the pinned runner.
The contract starts with a decoded reference. `PipelineAgentJobRequest`
already carries the job. A case-insensitive `RunnerJobRequest` is a reference.
In `RunnerJobRequestRef.cs` the names are `id`, `runner_request_id`,
`should_acknowledge`, `run_service_url`, and `billing_owner_id`. Acquisition and
the optional acknowledgement use `runner_request_id`. A failed acknowledgement
is best effort except that job-not-found on an ephemeral runner ends the run
successfully without acquiring the job.

| Reference | Connection and request |
| --- | --- |
| Missing or empty service URL | Load the primary credential with `allowAuthUrlV2=false` and use the configured server. The [VSS GET](../locations/locations.tsv) uses the `GetJobMessage` location and `messageId`. |
| Service URL present | Allow migrated runner credentials and resolve `acquirejob` relative to that URL. POST `jobMessageId`, `runnerOS` equal to `Linux` and optional `billingOwnerId`. |

The optional billing owner used later for completion comes from the acquired
message. The job's own message type selects the service for renewal and
completion. The runner's registration token cannot substitute for the job's
`SystemVssConnection` token. The production libraries
[service_rules](../../service_rules/src/lib.rt) and
[endpoint_rules](../../endpoint_rules/src/lib.rt) cover that selection.

## Interpreting a reply

Successful HTTP status classification is 200 through 299. Returning a usable
job also requires successful body decoding. Transport exceptions, including
an authorization exception, reach the retry filter separately. For a failed
response, deserialize `source`, `statusCode` and `errorMessage`. Only an exact
`actions-run-service` source assigns typed errors. Code 404 is missing for
all three raw operations. Codes 409 and 422 are terminal only for acquisition.
A gateway's bare HTTP 404 is a generic failure. The diagnostic truncates an
unhandled body after 200 UTF-16 code units, appending `[truncated]`.

The inner request loop allows five attempts. The retry delay is random in
[5000, 15000) milliseconds. A typed skip does not retry. The first skip incurs
no throttle delay. Later skips use the exponential helper with attempt
`count - 2`, minimum and coefficient of one second and maximum of one minute.
Successful acquisition resets the count. For another exhausted raw error,
defer enabled auth migration for 60 minutes and return to polling. The VSS
branch uses its own generic retry and propagates exhausted errors.

## Completion

| Job kind | Normal completion owner |
| --- | --- |
| Run Service job | Worker sends `completejob` |
| Legacy plan version at least 8 | Worker raises the job-completed plan event |
| Older legacy plan | Listener finishes the agent request |

The outer completion loop has its own five attempts. Generic failure waits five
seconds even after the last attempt before aggregating errors. A missing or
unauthorized Run Service job aggregates immediately. A missing, insecure or
terminated plan reports failure. A missing or token-expired legacy agent request
is already finished from the listener's perspective. These are independent of
any retries in the underlying HTTP handlers. See the [contracts](src/lib.rt)
and [skip and collision lemmas](proofs/Lib.antt).
