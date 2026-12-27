# Checking external references without reconstructing fields

The production validity rule uses the number of nonempty components before the first `@`, presence of the separator, absence of an extra one, and nonemptiness of the suffix. This scan uses the same [rule](../uses_policy/README.md) in two stages. It checks the number of components as soon as it sees the separator and remembers only whether a suffix exists. A repeated separator permanently rejects the input.

The [repository parser](../uses_repository/README.md) constructs the actual name, path and revision. The `one` theorem relates each state transition to a count saturated at two. The `equivalent` theorem relates their acceptance for arbitrary lists of bytes. It covers empty components, mixed separators, arbitrary refs and all invalid inputs. The proof concerns only the external branch. The runner's library string splitting and its interpretation of UTF-8 remain separate integration boundaries.
