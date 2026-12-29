# Bootstrap of the original anonymous pipes

A successful process-launch callback leaves the worker with two handles.
The first is the output end supplied by the listener, which the worker
opens for reading. The second is the input end supplied by the listener,
which the worker opens for writing. The worker accepts a normalized
`spawnclient` command plus exactly two nonempty handle names.

The callback can return while the worker process is still running.
Immediate local-copy disposal and later stream disposal have distinct
orders. A thrown callback skips both immediate disposals. The latter
model assumes each present stream is disposed successfully.

The handle labels stand for present nonempty command arguments after
tokenization. Process creation, command-line escaping and OS ownership
remain outside these contracts. No descriptors are opened.
