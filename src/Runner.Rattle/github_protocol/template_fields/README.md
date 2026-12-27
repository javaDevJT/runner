# Named template properties

For each of the 83 properties reachable in [worker templates](../template_nodes/README.md), the descriptor gives the parent mapping, ordinal spelling, child definition and required flag. The guard derives these from the embedded schemas. A slot includes its parent, so changing a type on one of two mappings with the same property name does not change the other.

The action schema has 41 properties. The run form of a composite step requires `run` and `shell`. Its uses form requires `uses`. Each workflow evaluator has 21 properties and requires `image-name` on a snapshot mapping. Both evaluators declare service `command` and `entrypoint` strings. The [separate feature switch](../comparison_policy/README.md) controls conversion.

Schema requiredness is evaluated after selecting a mapping alternative. It does not cover later semantic checks such as the action manager checking the execution definition or the converter validating a container image.
