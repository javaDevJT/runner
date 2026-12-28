# Result comparison by workflow method

The wrapper uses the following comparison for two successful results.

| Worker methods | Selected check |
| --- | --- |
| Continue on error, display name, condition, timeout | [Scalar equality](../shadow_scalar/README.md) |
| Step environment, step inputs, job outputs, run defaults | [Dictionary comparison](../shadow_dictionary/README.md) |
| Job container | [First field difference](../shadow_container/README.md) |
| Environment URL | [Serialized token](../shadow_scalar/README.md) |
| Job service containers | [Ordered services](../shadow_services/README.md) |
| Snapshot request | [Snapshot comparison](../snapshot_compare/README.md) |

An [argument conversion](../shadow_arguments/README.md) or evaluation
error takes the exception comparison path first. The rule selects one
comparison observation. It does not cause evaluation of the other
methods. Action manifest methods bypass this selector.
