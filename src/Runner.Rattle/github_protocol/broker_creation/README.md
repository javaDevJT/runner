# Broker session response and teardown

The [request](../handshake/README.md) sends a task agent session. Its
response goes through the [raw credential handler](../poll_failures/README.md)
before the broker sees any status. A first challenge when credentials
are available can request a refresh or proxy retry. Only the final 401
raises the unauthorized error. A final 407 reaches the client as an
ordinary failure. The client maps 403 to access denied and 409 to
session conflict. This is the context for the production
[broker failure selector](../../identity_rules/src/lib.rt).

The [model](src/lib.rt) passes the resulting error into the
[migrated-session trial](../broker_trial/README.md). A requested
credential refresh is not a failed attempt. The [examples](proofs/Lib.antt)
distinguish a terminal client rejection, deferral during migration and
an eighth conflict on a separate counter.

## Accepted does not imply a usable session

The [typed sender](../raw_reader/README.md) treats any 2xx response as successful.
The [raw decode contract](../flow/README.md) is shared with acquisition,
which uses the same non-collection decoding path. A 204, a zero-length
body, a non-JSON media type, a JSON null or a caught `JsonReaderException`
returns a null session. A different exception escapes. The broker passes
the null result through. The listener reports success and installs its
migration handler, then needs to dereference the session to poll.

| Value returned by the broker | ID available to poll | Eligible for deletion |
| --- | --- | --- |
| Null session | No | No |
| Session with empty GUID | Yes, empty | No |
| Session with nonempty GUID | Yes | Yes, subject to shutdown and revocation |

`opened` reports success, whether to install the handler, whether to clear
the prior error tracker and the nullable ID state. `close` records
unsubscription and the DELETE timeout. A revoked token allows handler
removal but prevents the request. An outer skip bypasses both. The C#
controller suppresses deletion exceptions only for run-once mode.

The result classification is the pinned C# behavior. The replacement can
reject a missing ID earlier. Validated session identity, transport I/O and
successful handler registration are observations outside this proof.
