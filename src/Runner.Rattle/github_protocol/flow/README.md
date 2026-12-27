# Production policy proofs

[Source obligations](sources.tsv) · [Rattle composition](src/lib.rt) · [AnTT terms](specs/Lib.antt) · [Additional theorems](proofs/Lib.antt)

This package directly depends on the runner's `endpoint_rules`,
`service_rules`, `backoff_rules` and `policy` plus the [jobs](../jobs/README.md) and
[leases](../leases/README.md) specifications. Calling their functions in the
proof build checks that changes to the production rules still establish these
cross-function properties.

* The endpoint-index scan distinguishes no match, a unique match and a
  duplicate. An induction counts true entries independently of the production
  scan. Credentials require the case-sensitive OAuth scheme and nonempty
  access token. The caller must supply the scheme and token from the selected
  endpoint. The proof does not parse the endpoint array.
* A missing acquisition URL uses the configured server and its primary
  credential. Run Service can use migrated credentials. Only acquisition
  selects the runner channel. Renewal and completion always use both the
  endpoint and credential from the job, or have no target. An absent job
  connection cannot fall back to the runner connection.
* Only a successful response containing a decoded object permits use of a
  job or renewal. Completion also permits an empty success. Only errors from
  the expected service with an operation-specific body code are terminal in
  this response path. Transport exceptions, including an unauthorized
  exception, have their own handling. The request counter starts at one.
* A worker may start only after a grant in the observed response prefix, if
  cancellation has not been requested and the renewal task has not stopped.
  A pending prefix leaves the listener waiting. A finished renewal task has
  precedence over cancellation. The next successful lease interval is 60 s.

## Distinguish SDK return values from usable data

The C# raw HTTP client can report a successful call with a null value. For
these POSTs it only attempts object decoding when status is not 204, headers
exist, the body length is unknown or nonzero and the media type matches
`application/json` ignoring case. A JSON null or a caught JsonReaderException
also returns the default reference. Other decoder exceptions can propagate.
The listener dereferences the acquired job on entering JobDispatcher and
the renewal result while tracing its expiry, before signaling a first grant.
Completion uses the separate no-result path.

`upstream_result` retains the original distinction. `http_decision` checks
the Rattle policy at the point a response is usable. Treating a null as a
failed attempt earlier changes retry timing in this malformed-response case.
Likewise, `retry_outer` is permission to schedule a further attempt after
cancellation checks. The original completion loop can enter another call
with an already canceled token. The proved rules do not claim that the
imperative listener, decoder or HTTP scheduler executed every step correctly.

For repeated skipped acquisitions, a successful acquisition resets the
counter. On increment, count one is immediate. Higher counts use
`min(60000, 1000 + (2^(count-2) - 1) * draw)` milliseconds with integer
`draw` in [800, 1200). Counts of nine and above saturate even at the minimum
draw. The nonnegative counter and sampled offset are inputs. The actual
entropy source is outside the proof. `next_poll` calls both production
counter and delay functions. `retry_delay` connects retry permission to the
production wait, including the exclusive 15,000 ms inner and 10,000 ms
first-renewal upper bounds. The outer completion delay is 5,000 ms.
