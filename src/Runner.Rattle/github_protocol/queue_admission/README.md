# What enters a worker queue

The queue interfaces apply different checks to the same job data.
The four [entry points](sources.tsv) have separate rules.

| Queue | Admission | Observable detail |
| --- | --- | --- |
| Live console | [Nonempty line and space](../console_policy/README.md) | An empty GUID and a negative line number can survive |
| Actions file | Nonempty timeline and record GUIDs | Timeline validation happens first |
| Results file | An initialized Results client | With no client, deletion may still be attempted |
| Timeline | Nonempty timeline GUID, nonnull record, nonempty record ID | The worker tries to install a queue before cloning |

The live item carries the final UTF-16 length, the record's identity
and the original optional line number. The identity is an opaque
handle. Zero in the example denotes the empty GUID.

The timeline rule preserves whether this call inserted a new
dictionary entry. A failed clone can leave that entry present and
empty. A later [queue pass](../timeline_pass/README.md) operates on
known timelines. Successfully cloned [record fields](../record_modes/README.md)
are a separate contract.

The three [worker file wrappers](../log_dispatch/README.md) first
check their arguments and whether the file exists. Only a generic
attachment uses both GUID checks. A summary or diagnostic upload
can be dropped for lack of a Results client even after a valid file
check. None of these three wrappers requests deletion. Log files
reach the queue through separate calls.

Each decision uses the observed queue depth or initialization state
at the relevant operation. The checks do not assert that concurrent
producers see identical state or that a host file operation succeeds.
