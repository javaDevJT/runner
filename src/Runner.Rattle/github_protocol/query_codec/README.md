# Encoding a query

The [ordered builder](src/lib.rt) covers the common `AppendQuery`
dispatch used by both raw and VSS HTTP clients. Its return value is
the query given to the URI builder, without the leading question mark.
The [trim proof](../uri_edges/README.md) removes every leading question
mark from an existing query. Existing escape sequences survive unchanged.

An incoming field belongs to the query, even if its name occurs twice.
Escape the name and value separately and add an equals sign between them.
Only an already populated builder needs an ampersand first. The single
name and value overload rejects empty strings. An enumerable allows them.
These overloads differ from the SDK's earlier list construction helper,
which can combine multiple values before enumeration.

| Input to the enumerable overload | Output |
| --- | --- |
| Name `a+b`, value `c d` | `a%2Bb=c%20d` |
| Name `tag`, value `é%` | `tag=%C3%A9%25` |
| Query `??a=%20`, then `a` with `+` and `a` with a space | `a=%20&a=%2B&a=%20` |

The source delegates escaping to `Uri.EscapeDataString`. The
[specification](specs/Lib.antt) makes the Linux runtime convention explicit.
Valid UTF-8 uses unreserved ASCII bytes directly and uppercase percent
escapes elsewhere. The proof covers arbitrary byte strings and finite
lists of pairs. The host supplies non-null, well-formed strings, the
prior URI query and the enumeration order. URI parsing, invalid UTF-16,
exceptions and final URI canonicalization remain outside this contract.
