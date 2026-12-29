# Response identity on an issued token

The SDK looks up `X-VSS-UserData` on the response headers. The first entry alone can change the token. Missing, null, blank and colon-free values leave both fields as they were. The [request header](../headers/README.md) is a different operation.

Every colon survives as a separator, including adjacent separators. The first component goes to `Guid.Parse`. Success assigns the parsed identifier and the second component, even when the name is empty. A parse failure leaves both members untouched and interrupts [validation](../token_validation/README.md). Anything after the second colon is irrelevant.

A valid UTF-8 encoding of the received string preserves the colon boundaries. A null first value is represented by the empty string. The host supplies the observed parse result as an opaque identifier or failure. The [proofs](proofs/Lib.antt) can use a short synthetic input and an arbitrary successful observation to check assignment without asserting a particular GUID syntax.
