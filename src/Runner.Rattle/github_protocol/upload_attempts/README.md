# Built-in artifact publication

The [model](src/lib.rt) separates four scopes. The
[source map](sources.tsv) points at the exact exception handlers.
The [proofs](proofs/Lib.antt) include concrete cross-layer examples.

## SDK request

The normal VSS error handler sees the response first. It throws for
proxy authentication (407) before asking the file client's override.
That override returns other 4xx responses and successful responses to
the upload loop. A 5xx causes an exception here.

For nonempty uploads, failed request construction and sends can try again
up to three attempts per chunk. A signaled cancellation propagates and a
local substream copy failure misses those retry handlers. A bare PUT for
an empty file goes straight to the sender. Each observed send includes any
retries already handled by the lower HTTP transport.

## File result

| Observation from the file client | Effect in the plugin |
| --- | --- |
| 201 | Add the full source file length |
| 409 | Write the error command and continue without queuing |
| Any other returned 4xx | Drain the shared queue, clear this worker's retry list and throw |
| Other returned status, including 200 and 204 | Add the file to the retry list |
| No response | The nullable status conversion fails. Log the exception and continue |
| Ordinary exception, including an unsignaled cancellation | Log and continue |
| Signaled cancellation, preflight stop or failure opening the file | Propagate |

A returned status and a thrown error are distinct inputs. For example, a
407 goes through the SDK exception path. A synthetic 407 returned directly
to the plugin would take the drain path. Neither counts any bytes.

## Worker and batch

For nonempty input the plugin starts up to two workers, limited by processor
count. Each worker observes an ordered subsequence of queue entries. IDs
stand for individual file paths, including repeated paths. `worker` computes
the complete retained list and signed 64-bit count for an arbitrary input
sequence. If a worker throws, its partial result is unavailable.
`join` combines successful results in worker creation order.

Only a nonempty retry list triggers twelve cancellable five-second waits
followed by one more pass over the listed files. A second nonempty list
throws. The host supplies scheduling, observations, the actual delay outcome
and the second pass result. No proof assumes a particular order of
concurrent dequeues.

## Association

Once copy starts, the plugin attempts to associate the artifact in a
`finally` block. An exception before copy assigns the size leaves it at zero.
A logged exception can instead allow a successful return with a partial
byte count. The error command and the association request are independent.
The model describes the request regardless of whether the service accepts
it. This applies to the runner's built-in plugin, not to transfers implemented
by an action's own code.
