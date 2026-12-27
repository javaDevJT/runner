# Ordinary decimal candidates in expressions

The SDK calls invariant-culture `Double.TryParse` with a leading sign,
decimal point and exponent allowed. The model makes the corresponding
ordinary ASCII syntax explicit. It accepts `+1`, `01`, `1.` and
`-.5e-2` and rejects `1+2`, `1e+` and a lone period. A signed
numeric token never grants an infix arithmetic operator.

The proof covers the state machine on all byte strings. The split
lemma lets a reader resume at an arbitrary position. The leading-zero
lemma holds for any suffix. Conversion accuracy, overflow, non-ASCII
spellings, special floating-point symbols, trimming and trailing NUL
handling are outside this ordinary-form model. The observed parse
decision controls the SDK route.
