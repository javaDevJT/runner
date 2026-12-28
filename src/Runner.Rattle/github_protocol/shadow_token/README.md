# Tokens passed to the comparison evaluator

The legacy worker calls `ConvertToken` immediately before a shadow
evaluation. It skips serialization for a null reference. A `NullToken`
is a real token and can take either form below.

| Input | Intermediate JSON | Modern type |
| --- | --- | --- |
| Missing reference | No call | Missing reference |
| Null token without a location | `null` | Null token |
| Null token with column zero | `{"type":7,"col":0}` | Null token |
| Empty sequence | `{"type":1}` | Sequence |
| Empty mapping | `{"type":2}` | Mapping |

The proof composes the [existing writer and reader](../payload/README.md)
against the modern type table. It quantifies over location and nonempty
payload flags. A numeric primitive stands for either finite numeric
spelling. Unsupported is a rejection observation. The proof assumes
successful serializer dispatch and population for valid tokens and covers
token kind. It makes no claim about byte equality, nonfinite numbers or
retention of every nested value.
