# Which exception reaches the listener

The [class inventory](../exception_keys/classes.tsv) drives the expected
VSS inheritance test. The [Rattle proof](src/lib.rt) calls the production
exception selectors for identity, visibility, key spelling, session expiry
and action resolution. It also follows the visible identity through the
[legacy recovery policy](../poll_failures/README.md).

1. Resolve the exact ordinary client key first. The only shared key is
   `VssAccessCheckException`. It denotes a different class from the
   Distributed Task `AccessDeniedException`.
2. When no key wins, classify the type name supplied by the SDK type
   resolver. The projection accepts lowercase fully qualified SDK names
   without assembly details. A bare unrecognized wire key does not establish
   identity. A failure to construct the class also loses its identity.
3. The VSS client preserves instances of the SDK's `VssException` hierarchy.
   It wraps ordinary exceptions in a generic service response error. A
   projected identity of zero means no specialized listener branch applies.
   A generic VSS service exception can also have that projection.

| Policy ID | Class or shared key | After VSS response processing |
| --- | --- | --- |
| 1 | VssAccessCheckException | Preserved |
| 2 | AccessDeniedException | Preserved |
| 3 | TaskAgentNotFoundException | Preserved |
| 4 | TaskAgentPoolNotFoundException | Preserved |
| 5 | TaskAgentSessionExpiredException | Preserved |
| 6 | TaskAgentAccessTokenExpiredException | Preserved |
| 7 | RunnerNotFoundException | Wrapped |
| 8 | VssUnauthorizedException | Preserved |
| 9 | HostedRunnerDeprovisionedException | Wrapped |
| 10 | UnresolvableActionDownloadInfoException | Preserved |
| 11 | NonRetryableActionDownloadInfoException | Preserved |

These numbers are internal labels. They are never sent to GitHub.
The [broker](../controller/README.md) can raise IDs 7 and 9 directly.
That distinction matters even to the legacy listener after a broker
redirect. The [examples](proofs/Lib.antt) exercise the VSS response path
only. The host still owns assembly resolution, deserialization, constructor
success and transport exceptions.
