# Snapshot versions

Both converters split the text on a period and require a nonnegative invariant-culture Int32 followed by a single `*`. The spelling survives, including leading zeros. A missing version supplies `1.*`. The primary evaluator writes a null property for a rejected string, overriding the constructor default. The comparison evaluator records a validation error on the same input.

The byte-level proof composes the [delimiter scanner](../subject_scan/README.md) with the [bounded decimal reader](../installation_input/README.md) for ordinary text without embedded NUL. It covers the maximum, one beyond it, empty majors, extra dots and leading signs. The separate `accepted` contract takes the framework's parse observation for other inputs. Both StringToken getters convert a null backing field to empty text. An explicit string cannot reach the comparison converter's null fallback. Schema validation can reject a property before either converter receives it.
