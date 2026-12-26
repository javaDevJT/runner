# Linux character classification

The production whitespace table supplies the character observation used
by [the reference scanner](../lex_scan/README.md). The bridge covers
every scalar value, including nonbreaking spaces, line separators and
the ideographic space. The table is a compatibility assumption about
the SDK's call to `Char.IsWhiteSpace`. Its implementation in the .NET
runtime lies outside the pinned runner sources.

The proof allows exactly one boundary difference between a keyword
and a numeric candidate. A period remains part of the number. Every
non-ASCII numeric delimiter is whitespace. Every accepted octal digit
is also hexadecimal, and neither radix accepts a non-ASCII byte.

The caller performs Unicode decoding. Valid supplementary scalars and
both surrogate units used to encode them are outside the boundary set.
The [number converter](../lex_number/README.md) still observes the
Int32 and floating-point conversion results separately.
