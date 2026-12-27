# Legacy renewals at the HTTP boundary

The configuration and renewal paths share the VSS test for content.
A renewal reads a direct task-agent request object. An absent response
entity produces the default object reference, which is null.

| Successful response | Observation at the await |
| --- | --- |
| 204, missing header collection or declared length zero | Assign null |
| Unknown length with missing or wrong media type | Throw before assignment |
| Eligible JSON content decoded as null | Assign null |
| Eligible JSON content with a reader or conversion error | Throw before assignment |
| Eligible JSON object | Assign that object, then require a present lock time |

For example, a chunked 200 reply with no content type and no payload
does not declare its length to be zero. Checking the number of bytes
read first can change a recoverable exception into an assignment that
erases the existing expiry. The proof retains the media-type check
even when the receiver reports no bytes. JSON parsing itself is an
input.

The [VSS error envelope](../completion_envelope/README.md) supplies
the two typed catches shared with request completion. A proxy challenge
or an unrelated error object is insufficient. A successful read of
the expiry feeds the [production lease decision](../lease_policy/README.md).
