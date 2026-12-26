# Which expression token can follow another

The two pinned SDK lexers use the same predecessor lists. The first
test rejects an illegal pair, then the stack test checks nesting. The
proof uses local numeric codes so it can quantify over every possible
pair, including unsupported values.

| Code | Meaning |
| --- | --- |
| 0 | No previous token |
| 1, 2, 3 | Open group, index, call |
| 4, 5, 6 | Close group, index, call |
| 7, 8, 9 | Comma, dot, wildcard |
| 10, 11 | Prefix negation, binary operator |
| 12, 13, 14, 15 | Null, Boolean, number, single-quoted string |
| 16, 17, 18 | Property name, function name, named value |
| 19 and above | Unexpected or unsupported |

A raw literal can be compared. It cannot immediately precede an index or
dot. Thus `true.foo` and `'x'[0]` fail the local grammar check, while
`(true).foo` reaches property lookup. Successful lexical validation does
not establish what value the lookup will return. An empty function call
has legal delimiters, with arity checked separately.
