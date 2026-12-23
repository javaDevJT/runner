# Expression availability along a template path

This model takes the path of [template types](../template_nodes/README.md) selected by the evaluator and the set of supplied [requirements](../template_requirements/README.md). It proves the expansion decision for any number of levels, duplicates and empty declarations.

* An empty root has no expansion context. An empty child inherits its parent.
* A context-bearing child adds its dependencies to its ancestors' set. Every dependency must be available at that level. The available set stays fixed throughout this evaluation, so an unmet requirement persists.
* Job and step evaluators add missing expression values as null and missing functions as no-ops. Both count as a supplied key. An action manifest instead uses actual registrations, with extra values overriding same-name values. A function cannot be supplied as an extra value.
* Conversion to the comparison evaluator recognizes only the five exact registered spellings. A failed conversion can cause a [comparison diagnostic](../comparison_policy/README.md).

The caller maps context names to the 16 typed requirements using the SDK's case-insensitive membership. The comparison switch receives raw names. The path begins after successful schema and context construction. A missing context can leave a token unexpanded. Whether the caller subsequently accepts that token depends on the target type.
