# Where the category is transmitted

Three field routes have separate presence rules.

| Parent | Field | Rule |
| --- | --- | --- |
| Run Service annotation | `isInfrastructureIssue` | Only true |
| Run Service completion request | `infrastructureFailureCategory` | Non-null, including the empty string |
| Legacy timeline issue | `category` and `isInfrastructureIssue` | Normal member inclusion on a retained issue |

The [completion model](../completion/README.md) clears the category on
a dispatcher-generated worker failure. A plan event and a finish-request
patch have no job-level category field. This says nothing about the
presence of a separate legacy timeline issue.

Each emitted key comes through the existing [Run Service](../fields/README.md)
or [timeline](../timeline_fields/README.md) member selection contract.
These contracts check names and inclusion, assuming the declared
contract is used by the serializer.
