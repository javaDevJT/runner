# Invariant G15 in expressions

The host supplies the input sign and a finite value rounded to 15
significant decimal digits. For zero, pass one digit and exponent zero.
For any other finite number, remove trailing fractional zeros and count
the remaining coefficient digits. Supply the **rounded** decimal
exponent separately, even if rounding carried into a new decade.

The [general format](https://github.com/dotnet/docs/blob/main/docs/standard/base-types/standard-numeric-format-strings.md#general-format-specifier-g)
determines the notation. The model reuses the
[manifest threshold](../manifest_policy/README.md) and counts the
resulting digits, point, leading zeros, uppercase E and signs. Fixed
notation covers exponents −4 through 14. For example, `0.0001` takes
six units and `1E-05` takes five. The finite model rejects impossible
digit counts and powers outside its working range. It does not assert
that every accepted pair is reachable or prove floating-point rounding.

Legacy expression conversion preserves the host's sign of negative
zero. The newer evaluation path converts both zeros to positive zero.
Direct token formatting in both readers still uses the unmodified value.
This distinction affects text comparison and the cost of a
[numeric JSON leaf](../json_leaf/README.md). Infinity and NaN are outside
this finite-width calculation.
