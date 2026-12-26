# Request and response serialization

[Body selection](../routes/README.md) determines the serializer. Broker session
creation, acknowledgement, and all three Run Service requests construct
`VssJsonMediaTypeFormatter(true)`. Its first Boolean bypasses safe collection
wrapping. The constructor still uses camel-case enum text. The parameterized
request formatter can instead read `enumsAsNumbers`, `msDateFormat` and
`noArrayWrap` from the first matching Accept parameter. Normal dictionary keys,
including output names, retain their source spelling. Numeric mode replaces
enum keys with decimal text.

A top-level enumerable gets a count/value wrapper unless wrapping is bypassed
or the type is a byte array or JObject. Explicitly supplied wrappers still
carry their declared fields. Both the VSS and raw response readers unwrap
JSON collections through Value with the same type exceptions. Their error
paths differ as described in [transport](../transport/README.md).

| Step source | Run Service value | Results code |
| --- | --- | --- |
| No status | null | 5 |
| Pending | pending | 5 |
| InProgress | inProgress | 3 |
| Completed | completed | 6 |
| Delayed | delayed | 0 |
| No conclusion | null | 0 |
| Succeeded | succeeded | 2 |
| SucceededWithIssues | succeededWithIssues | 2 |
| Failed | failed | 3 |
| Canceled | canceled | 4 |
| Skipped | skipped | 7 |
| Abandoned | abandoned | 0 |

[Publication](../publication/README.md) supplies the numeric Results paths.
[Completion](../completion/README.md) supplies annotation levels. Unknown has
the default zero value and is omitted. Known levels use `notice`, `warning`
and `failure` by default. Run Service job telemetry takes the PascalCase enum
name before serialization. The [legacy worker event](../job_telemetry/README.md)
uses the VSS enum formatter and suppresses the default type. Step and job
field presence is covered by [fields](../fields/README.md).

Results requests use DTOs with snake-case naming. Launch uses its own
ordinary JSON formatter. Both feed sockets serialize the timeline wrapper
using StringUtil and UTF-8. StringUtil uses VSS settings with automatic date
parsing disabled. Escaping, encoding of dates and numbers, arbitrary Unicode
case conversion, custom converter execution and HTTP framework defaults
remain serializer responsibilities.
