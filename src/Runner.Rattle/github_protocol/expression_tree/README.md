# Maximum expression depth

The SDK checks depth after building the tree. The root counts as level one. A parenthesized group is not another node. A logical AND flattens a nested AND, and OR does the same for another OR. An alternating chain cannot use that shortcut.

The proof examines a path from each ordinary leaf toward the root. `parent` connects the production depth selector to the logical operators seen in the parser. `attach` retains the resulting kind so another parent can flatten it again. At a height of 50 a matching logical parent can keep that height. Any other parent exceeds the bound. A path that has already exceeded the bound stays invalid.

`valid` checks every supplied path, and `phase` combines that check with the [expression length and arity rules](../expression_limits/README.md). An empty collection triggers no depth error. The parser must separately account for empty expressions, illegal syntax, skipped operands and the construction of the complete set of paths.
