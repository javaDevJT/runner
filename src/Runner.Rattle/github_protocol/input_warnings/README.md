# Input warning sequence

The [individual warning contracts](../input_notices/README.md) supply message formatting. This model constructs their arguments from the evaluated user-input dictionary and manifest declarations. It reports deprecations before trying defaults. The optional aggregate warning comes after defaults, only for repository actions. An unknown input remains an input to the handler.

Supplied entries are unique under the evaluated dictionary’s ordinal ignore-case comparer and arrive in enumeration order. Each entry holds a host equality class and the observed spelling. Class 1 represents `entryPoint` and class 2 represents `args`. The container valid-name set reserves both spellings before adding declarations. The model assumes enumeration in insertion order with no removals. Duplicate declared keys keep their first spelling in this set.

The deprecation table instead maps exact strings. An empty message still produces a warning, while another spelling in the same folded class can be valid without a deprecation warning. The [proofs](proofs/Lib.antt) include both cases. Default evaluation, masking, localization and delivery of the resulting warnings are separate operations.
