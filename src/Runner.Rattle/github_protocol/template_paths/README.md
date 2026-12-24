# Selecting expression paths in a Linux job

The production [container rules](../../container_rules/src/lib.rt)
make two decisions. Job setup publishes the physical checkout as
`github.host-workspace` when `DistributedTask.UseContainerPathForTemplate`
is true, even for a host step. The container step alone rewrites paths
for input evaluation. The caller supplies the result of
`Variables.GetBoolean` with a false default, the selected step host
and the container hook and ID observations.

The [host and traversal rules](../input_paths/README.md) distinguish
the original expression dictionary from an unchanged clone. The
reference processes cloned `github` before `runner`. A failed traversal
prevents evaluation and a first failure skips the second root. The
Linux adapter currently reuses the host view in the unchanged case.
Equivalence assumes the values remain stable until evaluation.

| Member | Action |
| --- | --- |
| Exact key `host-workspace` at any depth | Preserve the whole value |
| Nonempty string | Resolve for the step host |
| Ordinary dictionary | Visit the children |
| Separate case-sensitive dictionary | Fail the ordinary dictionary assertion |
| Empty text, array, number, Boolean, null or another opaque kind | Preserve |

Type codes 1, 2 and 3 denote text and the two dictionary classes in
that order. Every other code is opaque. The assertion behavior follows
from the concrete class preserved by cloning. The key comparison is
case-sensitive even inside an ordinary case-insensitive dictionary.

The [tracking record](../workspace_paths/README.md) supplies distinct
pipeline and checkout paths. The [hashFiles reader](../expression_files/README.md)
prefers a host key even with the switch disabled. A present nonstring
blocks fallback to the regular workspace. Enabling the switch overwrites
that key with a string before input evaluation.

These proofs bind the production selectors and specify their composition.
The caller still owns classification of parsed values, cloning, recursion,
translation against installed mount paths and actual input evaluation.
