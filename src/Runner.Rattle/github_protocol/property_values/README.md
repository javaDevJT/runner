# Property names and scalar validation

The C# property collection checks each name and value on insertion by
default. Its item writer repeats the value check. The [contracts](src/lib.rt)
preserve the units used in each check.

| Input | Accepted values |
| --- | --- |
| Name | 1 to 400 UTF-16 code units, no whitespace at either edge, all units allowed |
| String or required textual representation | Up to 4,194,304 UTF-16 code units, all units allowed |
| Byte array | Up to 8,388,608 bytes |
| DateTime | Either sentinel, or a specified kind with UTC value from 1753-01-01 through one day before DateTime.MaxValue, inclusive |
| Double | Either zero or magnitude from 2.23E-308 through 1.79E+308 inclusive, using the rounded binary64 thresholds |
| Int32 | The SDK's explicit validator accepts every Int32 |

The caller supplies Unicode categories and whitespace decisions for
individual .NET characters, including each surrogate separately. CR
and LF survive the control check even though the name edge test can
still reject them. The [proofs](proofs/Lib.antt) cover whole sequences,
the two signed zeros, boundary neighbors, negative infinity and NaN.

DateTime ticks count 100-nanosecond intervals since 0001-01-01. UTC
conversion is a host observation. Positive IEEE 754 binary64 values
are ordered by unsigned bit pattern and all exponent-all-ones patterns
lie above the maximum. The contract checks the magnitudes at the bit
representation boundary. It assumes the host's DateTime representation,
Unicode tables, decimal parsing and floating-point encoding.

The [source check](../callbacks.py) evaluates the integer products,
translates the UTC limits to ticks, and rounds the four SDK literals
to binary64. It requires symmetry before reducing the two signed
intervals to one magnitude test. A one-tick change to the upper
boundary or a change to either negative limit fails this check.
