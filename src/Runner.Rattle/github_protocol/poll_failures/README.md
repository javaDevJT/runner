# Authentication and typed poll failures

Three HTTP paths precede [listener recovery](../polling/README.md).
The [C# dispatch](sources.tsv) determines which headers matter.

| Client | 401 | 302 | 407 |
| --- | --- | --- | --- |
| OAuth grant | Bearer required | Bearer required | Pass |
| Fixed access token | Challenge | Realm required | Pass |
| Raw broker | Challenge | Pass | Proxy retry if available |

Bearer means that at least one `WWW-Authenticate` value contains
`Bearer` ignoring case. Realm means at least one value of
`X-TFS-FedAuthRealm`. A fixed token provider never prompts, even when
its inherited credential recognizes a challenge. The [normal VSS
handler](../transport/README.md) tries the provider, uses a one-based
attempt index and stops early for an authenticate-error header only
after the first attempt. The raw path has at most one retry for
credentialed requests. It invalidates the previous token on a 401
or 407. A final 407 reaches the client. A final 401 becomes
`VssUnauthorizedException` before broker error decoding.

The [contracts](src/lib.rt) take header observations and resolved
exception types as inputs. `legacy` covers eight non-retry cases
before session replacement, migration and backoff. In `poll`,
`AcknowledgeJobNotFound` cannot terminate a broker GET. The same
error on acknowledgement has separate [effects](../controller/README.md).
`InnerRetry` denotes eligibility subject to the SDK's remaining
budget. No contract assumes that an arbitrary HTTP error contains
a trustworthy type name or that a retried request will succeed.
