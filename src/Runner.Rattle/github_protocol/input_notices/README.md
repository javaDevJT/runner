# Action input warnings

The manifest reader recognizes `default` and `deprecationMessage` without regard to case. Its deprecation table uses exact input names. A supplied `ABC` can satisfy an `abc` declaration without inheriting its deprecation notice. A declared empty message still produces a notice on an exact match. Defaulted inputs produce none.

The runner checks supplied keys for deprecation before [adding missing defaults](../action_inputs/README.md). A failing default can prevent the aggregate warning. After defaults, only repository actions warn about unexpected user keys. Containers reserve `entryPoint` and `args` before adding declared keys to the case-insensitive set.

The model renders the actual warning strings. It accepts the already deduplicated valid and unexpected lists in observed enumeration order. The special-name checks model the ASCII spellings of the SDK constants. General Unicode equivalence and masking of the rendered warning are separate responsibilities.
