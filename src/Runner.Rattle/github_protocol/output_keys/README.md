# Output definitions and publication

The reader accepts `description` and `value` in either order. Both are optional. Each is admitted once. These two exact spellings are disjoint under the duplicate comparer, so two bits suffice once the key is classified. Any other property fails the schema, even in metadata belonging to a Node or Docker action. The [proof](proofs/Lib.antt) connects the key decoder to the two [schema properties](../template_fields/README.md) for arbitrary input.

An output without a value never produces an assignment. A composite action with a value needs successful output evaluation and a string before the [context publication](../composite_outputs/README.md) decision. For another handler only the schema check applies. Failure here denotes an unusable definition or failed evaluation, without specifying diagnostics or changing any earlier output.

The input represents the literal keys of one mapping and the observed outcome of evaluation. The [metadata reader](../manifest_metadata/README.md) checks the scalar or expression content. These contracts assume a valid surrounding mapping, an accepted output key and no independent reader errors.
