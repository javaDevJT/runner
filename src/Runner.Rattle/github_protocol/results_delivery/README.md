# Results delivery policies

An ordinary Run Service job selects Results-only mode. A legacy job
uses the same counter for exceptions during file and step updates.
After four observed exceptions the legacy path disables the client.
Success does not clear previous exceptions. Results-only delivery
continues even after the fourth failure. [The native decisions](../../wire_rules/src/lib.rt)
store four as the saturated count. The agreement contract checks each
decision against an uncompressed increment at the same boundary.

The SDK initializes a signed counter to one and consumes the current
value when it constructs the request. The local worker stores the
last issued number. The first permitted update therefore gets one.
A local worker skips an unavailable external ID and stops allocating
numbers above `Int32.MaxValue`. This bound is deliberate. The
[reference sequence](../results_batch/README.md) includes unchecked
wrap. The upstream client groups Task records by parent and each request
has an ordered `Steps` collection.

The local `pair` decision permits two adjacent, distinct identified
top-level records only in Results-only mode, with no earlier delivery
failures, two available positive change numbers, and caller evidence that the
previous task completed successfully and the next ordinary foreground
step needs no blocking preparation. The previous task can be setup if
no job-start hook intervened. The worker determines which
records are ready. The proof assumes that observation. Separate models
describe the records and their order within each request.

The acknowledgement rule applies to step summary metadata, step log
metadata, job log metadata and workflow step updates. A final 401
never enters the formatter. On any other delivered status the caller
requires a decoded object with `Ok` true. This describes the status
after any retries. It never authorizes a signed URL or accepts a blob
PUT. Both go through [separate reply checks](../direct_reader/README.md).
