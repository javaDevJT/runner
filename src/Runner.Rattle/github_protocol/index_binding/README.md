# Lazy evaluation of the bracket operand

The [reference rule](../index_demand/README.md) tests for a collection
before constructing the index helper. The Linux path decides whether
to run the expression while still parsing every operand.

| Expression | After successful parsing |
| --- | --- |
| `(true)[fromJSON('!')]` | null |
| `github.missing[fromJSON('!')]` | null when the property is absent |
| `fromJSON('[]')[fromJSON('!')]` | Invalid JSON error |
| `(true).*[fromJSON('!')]` | Invalid JSON error on the empty filter |

The receiver is a canonical job value. For arbitrary host objects the
SDK can have an object-kind value without a collection interface. Such
values are outside the Linux JSON domain. The caller supplies whether a
demanded key would throw and the result of lookup on normal completion.
