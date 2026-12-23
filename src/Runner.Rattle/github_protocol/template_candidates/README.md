# Selecting a template mapping

The SDK considers either a direct mapping or the mapping members of one ordered union. For example, an incoming snapshot mapping has just one mapping alternative. An action's `runs` can match a container, Node, plugin or composite execution. A composite step can be a run step or a uses step.

For each key that reaches the [ordinal lookup](../template_properties/README.md), the first matching definition supplies the child type and all matching definitions stay in order. A miss preserves the candidate set. This lets `name` leave a composite step undecided and a later `uses` resolve it. An unknown key may still raise an error elsewhere. It cannot erase the other candidates or undo an earlier selection.

`remaining` applies this transition to any finite sequence of such keys. Expression keys and already reported duplicates skip candidate selection. The closer checks for ambiguity before looking for missing required properties.
