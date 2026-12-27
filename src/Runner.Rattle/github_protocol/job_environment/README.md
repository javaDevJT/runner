# Linux job environment writes

The [current and legacy converters](sources.tsv) both receive the Linux
ordinal comparer. The model uses the [dictionary history](../step_dictionary/README.md)
representation. Each row carries the exact key identity, a case-folded
identity and a value identity. Value zero denotes the empty string.
The folded identity never decides a Linux job environment collision.

The [proofs](proofs/Lib.antt) distinguish an evaluation failure before
enumeration from a setter failure after a global write. The latter
leaves a global assignment and no corresponding expression assignment
for that pair. A successful layer takes independently supplied initial
dictionaries and applies the evaluated rows to both. The pair model
includes the empty-key and invalid-parent cases even if earlier checks
normally exclude them.

The caller supplies evaluated strings and the success of evaluation.
Later step overrides and deferred file-command writes are handled by
[other decisions](../environment_buffer/README.md).
