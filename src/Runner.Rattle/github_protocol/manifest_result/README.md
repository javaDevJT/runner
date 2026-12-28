# Action evaluator return comparisons

For loaded definitions, each present input token is serialized before
the [definition comparison](../manifest_equality/README.md) can decide
whether the two serialized forms match. A missing peer does not prevent
a serializer exception. The composite output dictionary comparison checks
both references first and skips serialization on a presence mismatch.

The [examples](proofs/Lib.antt) contrast those paths and show why the same
reordering can preserve a [dictionary](../shadow_dictionary/README.md)
while changing an [argument list](../shadow_list/README.md). The equality
handles represent exact ordinal strings or the results of serialization.
Exceptions from accessors and logging are outside these comparisons.
