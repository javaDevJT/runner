# Message polling through a sequence of replies

There are two retry decisions. The broker SDK can retry a failed request.
After it returns or throws, the listener independently handles cancellation,
reconnection, or termination. [Controller](../controller/README.md) supplies
the source and error kind. [Sessions](../sessions/README.md) supplies the
transport, exception, and backoff rules. The proof calls the worker's
HTTP policy with the SDK's retry classification. This checks the policy
function under those inputs. The caller must also supply that classification.

The recovery tags are those in [sessions](../sessions/src/lib.rt). A
version-denial flag means access-denied code 1. Without active migration,
that denial and a missing runner are propagated by dedicated handlers.
A broker wraps other non-retryable errors. A status-change cancellation
repolls immediately unless the caller also canceled. Session recreation
requires an expired session, no active migration, recovery enabled and
a successful attempt.

| Observed prefix of one pending read | Legacy listener | Broker listener |
| --- | --- | --- |
| Retryable errors 1–5 | 15,000–29,999 ms | 15,000–29,999 ms |
| Retryable errors 6–9 | 30,000–59,999 ms | 30,000–59,999 ms |
| Retryable error 10 | Continue in the longer interval | Propagate |
| Successful null response | Clear error count | Keep error count |
| Null at the post-try check | Increment the empty count, reset after a heartbeat, otherwise add a short delay above 50 | No extra delay |

The reference samples whole milliseconds with an exclusive upper bound.
It uses the preceding interval as a seed when supplied. The proof checks
the production delay for every sample against the allowed window without
assuming identical random sequences. It also calls the production session,
reset and empty-poll policies. The reset rule participates in the loop
proof, so a premature reset can change the eventual stopping decision.
The two counts saturate at their last observable thresholds. They
represent the policy up to counter overflow in the reference process.
They do not constrain the total number of polls. An empty iteration can
follow a retry delay in the legacy listener. A new read starts fresh.

`history` covers finite prefixes of successful null replies and retryable
exceptions. A message, cancellation or session-change event is handled
at its separate decision boundary. `legacy` models a decoded envelope
with a body and normalized key and IV presence. It selects the inputs of
the existing decoder. Decoding itself and malformed encodings are external.
