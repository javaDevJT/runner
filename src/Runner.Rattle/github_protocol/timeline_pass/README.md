# Timeline queue scheduling

The job timeline is registered at startup. Each pass first scans the registered timeline IDs, dequeuing records per ID. A detail queue can exist before its ID is registered. Such a queue waits for registration. The regular loop breaks **after** the 26th new record. A shutdown pass takes every available record. The [retry prefix](../record_replay/README.md) sits outside that count.

Only a batch with new rows considers its retry buffer. After merging, the worker attempts to create each unknown detail timeline when the Actions service is enabled. On success it registers the returned ID and requests another shutdown pass. A timeline-exists exception registers the requested ID without requesting another pass. Other creation failures leave the ID unknown.

The four dispatch results are whether the worker attempted a Results update, disabled that client, buffered the batch and sent a first job-state signal. They assume a valid batch and successful dictionary and task operations.

* Actions PATCH comes first unless the worker uses Results only. A failure reaches the outer catch and suppresses Results for the batch.
* An ordinary Results exception increments a counter shared with uploads. The contract takes the observed post-increment count. The fourth failure disables the client and emits an issue only when the Actions path is enabled. A failure while issuing this warning can reach the outer catch. The Results exception by itself does not buffer the batch.
* A successful outer scope clears prior retries and can release the job-state waiter. The state must belong to the job record.

A regular pass delays before its next scan. A shutdown pass repeats on a newly created detail timeline. Otherwise it raises only for a current main-timeline error with buffered variables. An earlier pass's exception list does not survive the loop.
