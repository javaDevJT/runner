# HTTP response content

[Content selection](src/lib.rt) is shared by the VSS and raw SDK readers.
A response other than 204 can carry content when the request method differs
from HEAD, content headers exist and the length is unknown or nonzero.
The media type must equal `application/json` ignoring case. The host has
already parsed the header and separated any parameters.

The VSS path starts after its response handler allows a typed read.
`Default` includes absent content and a null reference. Invalid media and
a caught `JsonReaderException` are different errors. Other decode exceptions
propagate. A non-null collection envelope can carry a null `Value`.
A null envelope fails during the property access. The reader ignores
`Count`. Single objects bypass this access. The
[raw service result](../flow/README.md) has a separate null policy.

On a VSS content-type error the SDK reads up to four chunks of 1,024
UTF-16 code units each from the current response stream. A short read
ends collection. The [loop proof](proofs/Invariants.antt) gives a bound
of 4,096 code units for any finite sequence of read results, including
partial prefixes and errors. A read larger than the request is impossible
for a conforming reader. The diagnostic can include the observed text.
The model keeps the length only and makes no disclosure or masking claim.
