# VSS verb shortcuts

The overload determines which body and reader to request. The single
type parameter on the worker's plan-event call describes the event it
writes. It does not ask the response reader to deserialize another job
event. [The location catalog](../locations/README.md) supplies the
independent expected verb for that call.

| Convenience call | Object content | Typed result available |
| --- | --- | --- |
| Delete | No | No |
| Get | No | Yes |
| Patch | Yes | Yes |
| Post | Yes | Yes |
| Put | Yes | Yes |

The boolean on the last four helpers distinguishes the response-only
and typed variants. All nine preserve location, route, version, query,
caller state and cancellation arguments. All three writing methods
construct object content using the client formatter. Only Patch
constructs its HTTP method from a literal. A direct send may instead
receive a stream or another caller-supplied body.

The synchronous wrapper waits for the asynchronous response. It
flattens an aggregate to count its members. A singleton exposes that
inner exception. Every other count rethrows the original aggregate.
The asynchronous runner calls avoid this synchronous conversion.
