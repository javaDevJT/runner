# Action manifest key dispatch

The Linux root and runs selectors are checked for every key against the C# converters. Unknown runs keys receive the local invalid marker. The converter alone would ignore an unrecognized key, while the runs schema has no loose-key fallback.

The two readers keep the spelling of a decoded string key. The schema uses ordinal property names and the reader separately rejects duplicate names ignoring case. The root switch handles five exact names. At the root a loose property can reach the switch and be ignored. For example, `RUNS` does not supply an execution section. The `runs` converter switches on fourteen exact names. A noncanonical key can fail earlier during schema validation.

Twenty-four equalities use the [schema member table](../template_fields/README.md) to check each root property, every handler-specific property and the declared input default against the parser. The same key can occur in several handlers. The [input metadata switch](../input_notices/README.md) also recognizes `deprecationMessage` through a loose key. The [handler selector](../action_runtime/README.md) compares the value of `using` independently.

The dispatch theorem consumes already-decoded keys. It does not admit an unknown value rejected by the schema, normalize key names, or override duplicate checks. The input metadata comparison covers the ASCII vocabulary.
