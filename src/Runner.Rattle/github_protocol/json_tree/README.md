# From a JSON token to expression data

In both copies of the classic converter, the root has depth one. A
value with 98 enclosing objects or arrays still gets the usual type.
With 99 enclosing containers even a null becomes a string through
`value.ToString()`. The conversion no longer descends into collections
at that depth. Unknown JToken types follow the same rendering path.

The table uses local numbers to distinguish input kinds. Codes 0 to 6
mean null, string, Boolean, float, integer, object and array. Both
number kinds use the double conversion. Code 7 requests rendering.
For the [strict reader](../json_reader/README.md) a numeric token has
the same double result, and unsupported input fails.

These contracts begin with a decoded token and stop before the actual
conversion to a double or text. Reader limits and malformed input may
prevent an example from reaching this converter. The proof separates
the adapter depth from the [container limit](../json_units/README.md)
applied while reading the input.
