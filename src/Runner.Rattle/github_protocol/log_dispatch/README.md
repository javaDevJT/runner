# Uploading the worker's files

The [worker](src/lib.rt) has two file queues. Files from the
[paging logger](../log_pages/README.md) request deletion. Attachments
from an action, step summaries and diagnostic logs leave the source
file with the caller. Generic attachments require a type. All three
caller paths check the name, path and file existence before enqueue.
The model assumes valid, nonempty timeline and record GUIDs for the
legacy queue, and host-formatted decimal counters beginning at one.

| Producer | Queue type and name | Recipient |
| --- | --- | --- |
| Timeline page | `DistributedTask.Core.Log`, `CustomToolLog` | Legacy task log and timeline record |
| Results block | `Results.Core.Log`, `ResultsLog` | Job log if the record ID equals the job ID, step log otherwise |
| Step summary | `Checks.Step.Summary`, caller name | Supplied step record |
| Diagnostic log | `Results.Core.DiagnosticLog`, caller name | Job-level diagnostic endpoint |
| Other attachment | Caller type and name | Original timeline and current record |

The GUID text and positive decimal file number in `relative` are host
inputs. A page path uses underscores and ends with `.log`. The first
Results block ends with `.1`. Only that file has `firstBlock` set.
The last file uses `finalize`. For a single file, storage uses one blob.
A threshold on the last write requires a nonfinal transfer and one
final append even when the new file has no rows. The [proofs](proofs/Lib.antt)
connect those decisions to the [storage protocol](../uploads/README.md).
The line count becomes due only upon successful final storage. Each
reported first operation assumes a successful signed grant.

A legacy log first calls `CreateLog` with the server name
`logs\<record-guid>`. On success, the queue appends the page bytes and
schedules a timeline patch referring to the created log. A different
attachment goes directly to `CreateAttachment`. The methods and request
objects are in the [VSS catalog](../vss_shape/README.md). In Results-only
mode neither legacy transfer runs and requested deletion can still proceed.

For recognized Results types, a missing client at enqueue skips upload
and attempts requested deletion immediately. If the client is disabled
after enqueue then the upload handler returns before cleanup. Otherwise
only a successful transfer can trigger requested deletion. A local delete
operation can fail. The contract reports the attempt. The host supplies
file operation outcomes, the observed queue state and service replies.
