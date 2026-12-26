# Sending the VSS query

The [caller](../vss_client/README.md) and [SDK](../vss_shape/README.md)
supply the ordered query declarations. The longest list at the pin has
seven slots. The [model](src/lib.rt) takes seven formatted strings in that
order, including placeholders for omitted values. Fixed slots ignore their
text. Only an included slot can append an [escaped pair](../query_codec/README.md).

| Request | Input | Query suffix |
| --- | --- | --- |
| Latest legacy package | No prior query | `?%24top=1&includeToken=True` |
| Outdated runner warning | Prior query `?a` | `?a&%24top=5&includeToken=False` |
| Update state | State `A`, trace ` %` | `?currentState=A&updateTrace=%20%25` |
| Create legacy session | Prior query `??` | `??` |

An omitted query preserves the original text, including any leading
question marks. On the first included field, the client trims those
marks and feeds the prior query to the builder.

A non-null empty agent name is eligible. A file item path is eligible
only when nonempty **before** normalization. Both slash characters
separate components. Remove empty components, join with one forward
slash and keep dot segments. A path consisting only of slashes
therefore sends `itemPath=`. The host supplies the result of
`String.IsNullOrWhiteSpace` on the original text.

The [examples](proofs/Lib.antt) cover the two package callers, report
order, an omitted cursor and empty names. The input assumes successful
caller formatting of IDs, dates and other variable values. For this
projection `None` means there is no new field. It does not imply that
the base address lacks a query.
