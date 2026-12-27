# SDK numeric conversion decisions

The initial input is trimmed as in `ExpressionUtility.ParseNumber`.
The floating-point conversion result is observed as failure or a
successful value with its NaN flag. The fallback tests lowercase
`0x` and `0o` followed by nonempty ASCII digits, then exact positive
or negative infinity spellings. Candidate selection and validation
are separate. The radix helper takes only the bytes after that prefix.

The model checks every radix digit before honoring a successful integer
conversion. It rejects a plus sign in a radix payload even if a converter
would accept that sign. Numeric NaN becomes an unexpected token. The
[reserved word](../lex_words/README.md) `NaN` reaches a different path.

The [ordinary decimal grammar](../lex_decimal/README.md) describes a
subset of the domain of the SDK parse. Floating-point values, range
checks in the runtime converters and the original trimming operation
are outside this decision proof.
