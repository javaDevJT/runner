# TaskAgent values on VSS writes

[Configuration](../agent_requests/README.md) sends this body to VSS. Each member has two independent questions. First determine where its value came from. Then use the declaration to decide whether that value has a wire key. Both inherited and directly declared fields matter.

| Member | New agent | Replaced agent |
| --- | --- | --- |
| Name | Configured name | Value returned by the service |
| Provisioning state | `Provisioned` | Value returned by the service |
| ID, status and creation time | CLR defaults, included | Existing values |
| Enabled, access point, links, status change time, assigned request, last completed request and properties | Null and omitted | Retained when non-null |
| Version and OS description | Current worker | Current worker |
| Ephemeral and disable update | Requested flags including false | Requested flags including false |
| Maximum parallelism | One | One |
| Authorization | New public key | New public key |
| Labels | As configured | Clear first and add the configured labels |

The existing object is updated in place. A server-populated request can therefore be serialized even when the lookup did not ask for it. An allocated but empty property bag or link map can also come back. The new authorization object has no existing client id or authorization URL. Its public key has a nonempty exponent and modulus. The model covers presence and field identity. It neither handles private material nor checks the actual key bytes.

The [base fields](../fields/README.md) and [derived fields](../queue_fields/README.md) determine names and omission. The model tracks CLR default scalars separately from null. `Present` covers supplied values whose specific content cannot affect omission. It assumes the configuration values and labels have already passed validation. The [runner administration API](../registration_forms/README.md) has a separate body and cannot inherit arbitrary server properties through this path.
