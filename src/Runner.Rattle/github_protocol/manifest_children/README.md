# Converted composite children

The [ordered assignment proof](proofs/Lib.antt) uses these field numbers.

| Slot | Assignment |
| --- | --- |
| 0 | Context name from the child ID |
| 1 to 5 | Condition, display name token, continue-on-error, timeout and environment |
| 6 and 7 | Script reference and [run inputs](../script_projection/README.md) |
| 8 and 9 | [Action reference](../uses_reference/README.md) and converted `with` mapping |

A null child fails at the ID read. A nonnull unrecognized subtype keeps
only that first assignment. The [adapter](src/lib.rt) preserves the order
and multiplicity of IDs, including absent IDs. It distinguishes a null
list, a present empty list and conversion failure. For successful
conversion the [manifest comparator](../manifest_equality/README.md)
later sees the nullable count and skips the child field values. A failed
step conversion can still change the exception comparison.
