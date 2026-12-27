# What a manifest comparison can detect

An optional diagnostic loads an action with both parsers. Both successful results must be non-null to compare the fields below. With a null secondary result the wrapper bypasses the check. With a null primary result and a present secondary one, it reports a difference.

| Object | Fields inspected, in order |
| --- | --- |
| Action | Name, description, serialized inputs, deprecated inputs and execution |
| Node | Version, main script, pre script, post script, init condition and cleanup condition |
| Container | Image, main entry point, serialized arguments and serialized environment |
| Composite | Nullable number of steps and serialized outputs |
| Plugin | Plugin name |

A difference or failure prevents later field checks. Matching CLR types outside these four execution families compare equal. Docker hooks and composite child commands can change without any mismatch under this comparator. The [lifecycle](../manifest_lifecycle/README.md) and [script projection](../script_projection/README.md) contracts cover properties that the diagnostic omits.

The model takes the outcomes of ordinal string comparisons, serialization and dictionary comparison as observations. A failed check represents an exception reached during that evaluation. The composed theorem preserves the primary result handle and distinguishes a mismatch from a comparator fault. Exceptions thrown by either load and repeated diagnostic suppression follow the [shared policy](../comparison_policy/README.md).
