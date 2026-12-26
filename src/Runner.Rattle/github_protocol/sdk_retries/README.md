# VSS send attempts and delays

The [transport rules](../transport/README.md) describe the two factories
and retry loop. These [contracts](src/lib.rt) use the production
`backoff_rules` and `archive_rules` decisions with independently stated
C# expectations. They operate on one complete send at a time, after
any host parsing and before a cancellable wait.

| Handler, ordinary priority | Retries after the first send | Retryable HTTP statuses before host shutdown |
| --- | --- | --- |
| Runner SDK connection | 3 by default, 3 through 10 with a parsed override | 429, 502, 503 and 504 |
| OAuth token exchange | 5 | Same four plus 500 |

The budget includes the first send. An override on an SDK request
can supply the initial count and minimum delay. A first priority
header of `Low` multiplies the resulting attempt count by ten and
doubles the floor. The production replay composition covers ordinary
priority using the handler's settings. It models cancellation as a
decision to stop issuing sends. The first attempt removes a stale retry
marker. Subsequent sends keep the request and set `X-Is-Retry` to `1`.
The actual transport can regenerate other headers.

A [request exception](../sdk_network/README.md) uses the nested cause
classification. A timeout thrown by the outer handler exits immediately.
Only a response can supply the first `Retry-After` header. A zero delta
is valid, while an expired absolute date is ignored. For a delay below
10 seconds or above 10 minutes, the SDK samples up to 29,999 milliseconds
above the nearer bound. A delay exactly on a bound passes through unchanged.

Without a usable header, the default exponential delay starts at
10,000 ms and adds `(2^attempt - 1) * coefficient`, capped at 600,000 ms.
The observed coefficient is from 800 through 1,199 ms. Every attempt
from ten onward reaches the cap. The [proofs](proofs/Lib.antt) check
the clipped exponent for arbitrary natural numbers, budget exhaustion,
distinct response profiles and delay precedence. The model uses integral
milliseconds. Host time, date parsing, entropy distribution and actual
scheduling remain outside the contract.
