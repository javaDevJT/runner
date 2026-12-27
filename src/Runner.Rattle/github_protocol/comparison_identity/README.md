# Equality of collection references

Within one evaluation, bound context values refer to the same underlying
object every time the same binding is read. The SDK compares matching
object or array kinds by reference. Two calls producing separate but
identically shaped dictionaries are unequal.

The [logical selector](../logical_values/README.md) passes through the
chosen operand. The proof checks that a collection selected by OR keeps
its identity through any remaining operands. It also checks selection
through AND with a truthy left side.

| Expression | SDK result |
| --- | --- |
| `github == github` | true |
| `(true && github) == github` | true |
| `fromJSON('{}') == fromJSON('{}')` | false |
| `fromJSON('[]') == fromJSON('{}')` | false |

The caller must assign the same opaque ID to every reference to a given
canonical collection and distinct IDs to distinct live collections.
The proof is conditional on this identity relation. It cannot establish
the relation for a caller that copies values or only compares bytes.
