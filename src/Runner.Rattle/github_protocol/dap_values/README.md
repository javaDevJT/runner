# Variable value redaction

A secret child always has value `***`, type `string` and reference zero. This applies before null handling and before expanding either kind of collection. It receives neither count and consumes no dynamic reference. The name and evaluation path were already [constructed](../dap_paths/README.md).

For other children the caller provides the result of masking the string, invariant G15 number, or fallback token. A masked number keeps type `number`. Boolean and null constants are rendered directly. Both dictionary types and arrays allocate references even if empty. Only the matching [count field](../dap_fields/README.md) is present.

The contracts model the value before serialization and the allocation counter before signed 32-bit overflow. The decimal spelling and masked text are inputs. They carry no claim that formatting or the host masker was correct.
