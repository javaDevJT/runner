# Binding the legacy YAML reader

The action wrapper uses the legacy result even when a comparison is enabled.
These contracts call all five production selectors. The expected decisions
come from [the reader](../yaml_values/README.md) and its independent
[number grammar](../yaml_numbers/README.md).

* `keyword` preserves null and boolean spellings. Mixed-case variants such as `TrUe` reach plain text.
* `number` reconstructs the numeric form by combining the production special-word table with the reference scanner for ordinary inputs.
* `digit` proves that the same byte check is valid at the first and every later position in a hex or octal sequence.
* `explicit` checks a tag suffix against a complete legacy tag URI. The caller has already recognized the tag syntax. The explicit string tag forces text, including on non-plain scalars. The legacy reader uses `!!string`. The shadow reader's `!!str` is a different name. `!!float` can accept a decimal integer but rejects a radix integer.
* `exponential` checks the notation for the rounded exponent under the [general numeric format](https://github.com/dotnet/docs/blob/main/docs/standard/base-types/standard-numeric-format-strings.md#general-format-specifier-g). The smallest fixed exponent is −4 and the largest is 14 for G15.

The contracts take decoded text and style, successful host conversion and
the rounded exponent at their respective boundaries. They leave tokenization,
the floating-point library, overflow handling and digit rendering to the
caller. A proof about `number` alone cannot establish that a host float parser
accepts exactly the same input as the reference scanner.
