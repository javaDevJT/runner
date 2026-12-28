# Which client needs an area lookup?

| Runner call | SDK client | Requested area |
| --- | --- | --- |
| Agent registration and queue operations | TaskAgentHttpClient | Tasks |
| Job acquire through ActionsRunServer | ActionsRunServerHttpClient | Tasks |
| Job timeline and logs | TaskHttpClient | Empty GUID |
| Location API | LocationHttpClient | Empty GUID |
| File container | FileContainerHttpClient | Empty GUID |
| Pipeline artifact association | PipelinesHttpClient | Pipelines |
| Broker and Run Service | BrokerHttpClient and RunServiceHttpClient | No VSS lookup |

The requested type supplies its first inherited resource area, before
extension type resolution. The public connection permits the empty GUID.
The special parent VSS connection rejects that request. A raw client
uses its base URL and handler directly.

For an admitted VSS client the result gives whether to query both
instance identifiers and whether the local provider can serve it.
An empty GUID uses that provider immediately. A matching server ID,
matching owner or on-premises type also uses it. A different hosted
area enters [provider resolution](../providers/README.md). A different
provider does not by itself imply that a network request succeeds.

The canonical GUIDs are data constants. This evidence neither trusts
an advertised URL nor widens the native runner's credential scope.
The native legacy API currently uses its configured tenant for discovery.
