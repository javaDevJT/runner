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
* A first broker session response can prompt one resend. The
  [raw handler](../poll_failures/README.md) and the
  [local selector](../../policy/src/lib.rt) preserve which credential
  source the session was using.

## Broker challenge and retry

The [decision proof](src/lib.rt) covers every status, both credential
sources, shutdown and a spent resend. It maps a federated SDK challenge
to an optional resend using the selected source. The Boolean inside
`Some` denotes whether that source is migrated. The token itself may
change on refresh.

| First status | Raw SDK decision | Running listener |
| --- | --- | --- |
| 401 | Invalidate and refresh | Resend with the same credential source |
| 403 | Return the failure | Finish the attempt |
| 407 | Invalidate, refresh and request proxy credential application | Resend with the same credential source |
| 409 | Return the conflict | Finish the attempt |

The handler makes at most one such retry. A final 401 throws an
unauthorized exception. A final 407 returns a response. Local shutdown
suppresses a resend. The proof covers the credential source and retry
eligibility. Transport-level proxy authentication, token acquisition,
cancellation races and actual delivery remain outside that projection.

The [outer trial](../broker_trial/README.md) processes failed status
results after the credential handler finishes. For example, a first
403 on a migrated trial with authentication migration allowed counts
a failure, defers for an hour and schedules a retry after 30 seconds.
First 401 and 407 responses still have a credential retry pending.
