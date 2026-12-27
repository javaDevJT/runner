# Comparison conversions

Both SDKs decide how to compare an operand pair using its runtime
kinds. Equal kinds bypass conversion. Mixed scalar kinds convert to
numbers, starting with a Boolean or null if one is present. A string
paired with a number then uses numeric parsing. Arrays and objects
are never converted to numbers by these comparisons.

The proof checks that at most two conversions reach a fixed point and
that the result is symmetric after swapping operands. For example,
`null` and `false` first become numeric zero and Boolean false, then
two numeric zeros. Equality of two strings instead keeps both strings,
even when each one looks numeric.

The numeric tags describe the six SDK kinds in this model. Their values
are independent of the JSON token encoding. Null is an actual operand
here, including when it resulted from a missing property.
