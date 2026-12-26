# Which image request survives

The worker evaluates the [primary schema](../template_methods/README.md) first. When comparison is enabled, the other evaluator gets a converted copy. Null input returns no snapshot. A string supplies the image name directly. The mapping branch accepts the three ordinal schema keys. Its `if` key uses [step conditions](../snapshot_condition/README.md). A validation failure takes precedence over the final image check. An empty primary image suppresses the request. The comparison converter checks only for null after validation.

[Version omission](../snapshot_version/README.md) differs from an empty property. A name or version mismatch stops comparison before any condition serialization. A present shadow condition is serialized, but the resulting JSON is unused. Only presence is compared. A serialization failure reaches the wrapper's exception handler.

The [comparison contract](../comparison_policy/README.md) keeps the original result or exception even when comparison fails. Cancellation beginning during comparison suppresses a difference. It does not suppress a fault in the comparator. The error lists are the extracted exception chains. The primary result handle stands for the exact object returned or thrown.
