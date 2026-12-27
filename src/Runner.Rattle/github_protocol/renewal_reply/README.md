# Renewal replies and the first grant

Both dispatch loops format their trace argument before releasing
the first-renewal signal. The method takes a string. Filtering trace
output cannot bypass evaluation of the interpolated member access.

| Observation | Pool client | Run Service client |
| --- | --- | --- |
| Await throws | Keep previous request | Pool local stays null |
| Null returned | Clear request, then fail the read | Fail the read |
| Object lacks expiry after decoding | Nullable value access fails | Non-nullable value can be read |
| Readable first object | Signal, then inspect the reserved agent | Signal only |

The [typed reader](../sdk_content/README.md) maps JSON null and
a response with no content to a null reference. An invalid media
type with content, or a JSON reader failure, throws. The
[raw reader](../flow/README.md) instead returns a default reference
in these two cases. A decoder that throws before assigning an object
belongs to the first row, even if its payload contained an expiry.

Before a grant, an unreadable return uses the initial retry budget
and never updates the local name. After a grant, a thrown call can
still use the last pool expiry. A normal return with an unreadable
expiry has already overwritten the variable. The [renewal state
machine](../leases/README.md) records the resulting failure to
compute a deadline as `NoLockTime`. The Run Service recovery path
reads a separate, never-assigned pool request.

These are protocol observations. The clock inputs use UTC ticks.
Date parsing, transport delivery and the outcome of a CLR exception
escaping the renewal task are separate concerns.
