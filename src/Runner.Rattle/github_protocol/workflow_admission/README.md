# Workflow input admission

For every path observation, context observation, input presence bit,
decoded tag and dictionary size, the linked check permits precisely
the continuations of the [setup input model](../setup_groups/README.md).
The decision requires no workflow input values, paths or log output.
An absent path bypasses the context lookup. With a path, a missing
context fails. With a context, an absent input member is valid. A
supplied member must hold an ordinary dictionary.

`JobExtension` reads `message.Variables` and `message.ContextData`
directly. The explicit constructor copies keys into dictionaries that
ignore case. The JSON constructor is empty. The data members for the
wire path are the `m_variables` field and `ContextData` property, so
the proof uses the comparer of each raw dictionary independently.
A missing variable collection can also be created by the getter.
The [expression key adapter](../expression_dictionary/README.md)
models ordinal comparison and ASCII case folding on the two labels.
The proof assumes a correctly decoded context type and key comparison
mode. Serializer configuration is separate.

Before setup, [mask initialization](../mask_setup/README.md) reads
`IsSecret` on each variable record. A null record anywhere prevents
this read, even if the workflow has no path. A record with a null or
empty `Value` is present and still contributes its key. The `ready`
projection composes only these two decisions. It assumes all unrelated
initialization and action preparation have succeeded.
