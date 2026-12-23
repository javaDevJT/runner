# Production HTTP and session decisions

The [contract](src/lib.rt) follows three production choices to their
observable consequences.

* The curl boundary accepts exactly three ASCII digits for status 100
  through 599. The SDK retry handler treats 101 as a protocol upgrade.
  A typed success still requires 2xx.
* The [selected connection](../flow/README.md) contributes both its token
  and the directory of its URL. A base path ending in a slash keeps that
  directory. A final component without a slash is replaced. The host
  supplies the parsed paths without the leading authority separator,
  query or fragment. General URI normalization remains a host operation.
* The first broker session response can cause another send. The local
  policy uses the credential's origin. The
  [raw handler](../poll_failures/README.md) uses the challenge and the
  remaining retry budget.

## Known difference at the first broker session response

The [difference proof](proofs/Lib.antt) records the complete set of
disagreements between the local resend selector and the first raw SDK
challenge for a running listener. It identifies the next send at this
layer. It does not compare eventual connections or count proxy exchanges
inside the HTTP implementation.

| Status | Current listener with migrated credential | Pinned raw SDK with federated credential |
| --- | --- | --- |
| 401 | Defer and send with primary | Refresh the active credential |
| 403 | Defer and send with primary | Return the failure to the broker |
| 407 | No explicit resend here | Attempt a proxy credential retry |
| 409 | No immediate resend | Return the failure to the broker |

For a primary credential the only difference here is 407. Stopping
prevents a local resend. The [outer trial](../broker_trial/README.md)
is a separate decision. The SDK only delivers failed status results to
that layer after the credential handler finishes. For instance, a first
403 on a migrated settings trial with authentication migration allowed
counts a failure, defers for an hour and schedules a retry after 30 seconds.
The first 401 and 407 are still pending at the handler.

A future parity change should remove the corresponding difference and
update the [local policy](../../policy/src/lib.rt), its caller, the
disagreement theorem and its intentional regression together.
