# When an index evaluates its key

Both parsers must still accept the key expression. The receiver determines
whether evaluation actually runs the key.

| Receiver | Computed key | Wildcard |
| --- | --- | --- |
| Scalar, including null | Return null without running the key | Fresh empty filter |
| Object | Evaluate once, convert primitive key to text | Values in order |
| Array | Evaluate once, convert key to a numeric index | Items in order |
| Filter | Evaluate once, then visit the nested collections | Flatten one selected level |

For example, `(true)[fromJSON('!')]` has value null. On an empty
array the very same invalid JSON still causes a failure. A subsequent
index on an empty filter behaves like the array for key evaluation.

Array positions use the mathematical floor of the converted number.
The host supplies its sign and floor, with no finite floor for NaN or
infinity. Negative zero passes. The dictionary supplies the primitive
test and the result of lookup after key conversion. A missing key and
a present key with a null value behave differently during projection.
