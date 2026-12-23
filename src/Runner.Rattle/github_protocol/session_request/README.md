# Linux session identity and teardown

The listener builds a [session body](../handshake/README.md) from the
configured agent, the installed runner version and the host's OS description.
The [identity contract](src/lib.rt) adds the machine and process owner and
selects the marker for a broker session. The Linux policy projects decoded
release fields to a description. A pretty name wins, a plain name may take a
version and the kernel description covers a missing name. The pinned caller
reads `RuntimeInformation.OSDescription` as a single value. Reading the
release file and reproducing CLR host behavior remain host obligations.

The request gate accepts canonical text for a previously parsed GUID. Empty
text denotes an absent ID. The all-zero value denotes `Guid.Empty`. A parser
must reject malformed IDs before the gate. The absence of a session differs
from a present session whose token was revoked. Only the latter can detach a
migration handler. Hosted shutdown and detection of a removed runner skip
the listener call entirely.

| Listener | Session DELETE | Timeout |
| --- | --- | --- |
| Legacy | Pool and session IDs in VSS route | 30 seconds |
| Broker | Session ID in query | 30 seconds |

A typed runner-removal exception in the poll loop suppresses session deletion
and schedules local cleanup. An HTTP 404 during session deletion itself has
no such exemption. See [listener dispatch](../controller/README.md) and
[error classification](../lifecycle/README.md).

## What can replace a pending return

The [proofs](proofs/Lib.antt) track a pending exception or return through
the runner's outer `finally`. Each row is reached only after earlier
operations have returned normally or their error has been caught.

| Operation | Effect of failure |
| --- | --- |
| Detach and shut down an existing dispatcher | Skip all later cleanup |
| Invoke listener deletion unless suppressed | Propagate for persistent runners. A one-job runner catches the exception and continues. |
| Dispose the polling token source | Skip local removal |
| Remove local credentials and configuration if scheduled | Propagate the local failure |

The booleans in the result mark the listener call, disposal and local removal
in that order. A listener call can return without sending a request.
`unwind` accepts any exception from the listener. `complete` derives the
narrower case in which only an attempted remote deletion can fail. The
result identifies which pending value or failure reaches the outer catches.
It preserves a pending update code only if cleanup lets it through. Network
outcomes, actual handler state and filesystem errors are observed inputs.

## The other DELETE

The inner message loop has its own [skip flag](../sessions/README.md).
After that gate, a legacy message needs a message ID and valid session
GUID. It uses a 30-second token and supplies the session ID in the query.
A revoked token does not appear in this decision. The broker method does
nothing. The caller catches deletion failures and clears the message in
either case. This proof returns the eligible request. A legacy listener
missing its session raises before the request, which the caller also catches.
