# Numeric observations for loose comparison

The [number reader](../lex_number/README.md) supplies the conversion
route for a trimmed string. Empty strings convert to zero. Null and
false also convert to zero, and true converts to one. A failed string
conversion makes the numeric comparison unordered. A literal NaN is
unordered even with itself.

These rules partition valid doubles into values below zero, zero, values
strictly between zero and one, one, and values above one. This suffices
to decide all comparisons with null or a converted Boolean. The remaining
comparisons within each open interval use the ordering supplied by the
floating point implementation. Both signs of zero have the same rank.

The host supplies successful parsing, the actual double's rank and its
order within an open interval. This package does not verify floating
point parsing or arithmetic. Two strings still use string comparison
without numeric conversion.
