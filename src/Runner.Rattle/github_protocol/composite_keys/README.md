# Composite step property names

Both action readers first restrict each step to the two mappings in `action_yaml.json`. A converter can recognize more workflow keys than this schema admits. In particular, `timeout-minutes` has a converter branch but no composite step property.

The [name proof](proofs/Lib.antt) relates the production classifier on **any decoded key** to the names in the [schema field table](../template_fields/README.md). It checks the required flag for each of the fifteen properties across both mappings, including the five names shared by the two alternatives. It checks every field and alternative against the [schema lookup](../template_properties/README.md). The unknown tag uses an empty spelling only as a witness for the table lookup.

This layer runs on literal keys. The reader's earlier duplicate check uses the host's ordinal ignore-case comparison. An expression key has its own reader path. Neither condition is inferred by folding or trimming a property name here.
