# Registration option consumption

A key can have an explicit argument and an environment value. The CLI wins even when its value is empty. The environment store already contains trimmed strings, as described in [startup](../startup/README.md). The lookup here also treats an empty environment value as absent. The command argument itself is never trimmed by this lookup.

The first field of the result indicates whether both stores lose the key at this call. A nonempty invalid value consumes the key and invokes the [prompt](../prompt_values/README.md) path, with no second lookup. A blank CLI value keeps both stores unchanged, including any shadowed environment value. A valid answer carries its actual text through to the caller. Whitespace alone satisfies the listener's nonempty validator on a raw CLI value.

The observations for server URL validation come from successful absolute URI parsing and ordinal comparisons of its scheme. A parsing exception means failure. A syntactically accepted HTTP URL can still fail later service checks. These rules specify the original listener's validation and have no authority over production network policy.
