# Direct Launch and Results replies

Twelve [direct operations](../routes/README.md) use the raw sender
that returns an HTTP response. [The selector](src/lib.rt) applies the
`NoOpCredentials` branch of the [handler](../poll_failures/README.md).
A 401 still becomes an exception. The sender exposes other final statuses
to its caller after the configured retry handler finishes. Direct JSON
reads call the formatter with no prior `IsJsonResponse` test and no
catch for a JSON reader error. Their decoded value or exception is an input.

| Operations | Acceptance after delivery |
| --- | --- |
| SummaryUrl, StepUrl, LogUrl, DiagnosticUrl | Decoded object. Only SummaryUrl skips the explicit null URL test |
| SummaryInfo, StepInfo, LogInfo, UpdateSteps | Decoded object with `Ok` true |
| Block, CreateAppend, Append | HTTP status 200 through 299. Response body ignored |
| Resolve V1 | Action dictionary conversion on every delivered status |
| Resolve V2 | Dictionary conversion on 2xx, error dictionary on 422, rate-limit error on 429, ordinary exception otherwise |

The first two rows perform their own content checks even on error statuses.
If the metadata reader returns null, accessing `jsonResponse.Ok` raises
a null reference exception. `NullMetadata` distinguishes that case from
a formatter exception, a missing grant or a decoded negative response.

A [grant](../uploads/README.md) advances to the next check. It does not
guarantee the URL can be used, the file is within quota or a later write
succeeds. SDK-managed Azure transfers have their own client.

## Launch conversion and exceptions

The [error text](proofs/Lib.antt) preserves the order of dictionary values,
inserting a period and a space between entries even when one message is
empty. A null message contributes empty text. A null entry faults. An
absent or empty error dictionary and a null response object use the reason
phrase, defaulting to empty text. Only a successful 422 conversion gives
the unresolvable exception. A 429 appends the pinned explanation to the
reason and skips the formatter.

A missing action dictionary passes conversion and fails the argument check
after the [resolution loop](../actions/README.md). A null collection or a
null value inside an existing dictionary throws during conversion, where
ordinary failures can retry. The proof distinguishes those outcomes from
completed resolution. It assumes the formatter's results, iteration order,
null flags and message strings are supplied faithfully.
