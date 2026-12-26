# Input metadata spelling

The [schema](../template_fields/README.md) names only lowercase `default`. Other nonempty metadata keys use the loose value definition. The converter then recognizes `default` and `deprecationMessage` ignoring case. The [classification proof](proofs/Lib.antt) relates the production decoder to those two comparisons independently.

For example, an unquoted Boolean under `default` is already text when the converter runs. Under `Default` the converter receives a typed token for later default evaluation. Under `deprecationMessage` it requires a string immediately. A description, a required flag and other loose properties do not by themselves change this converter’s output.

The input consists of one literal metadata key, the reader's duplicate decision and whether the observed scalar is already text. The comparisons use ASCII folding for these ASCII metadata names. Context permissions, key expression parsing and later evaluation have separate checks.
