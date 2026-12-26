# Template context declarations

The worker-reachable definitions refer to eleven named values and five functions. [The source guard](../templates.py) follows all 339 entries across the action and two workflow schemas. The lists keep JSON order to make updates reviewable. Runtime membership uses case-insensitive sets.

The template reader keeps `hashFiles(1,255)` and the four zero-argument status functions with both bounds. The evaluator looks for `hashFiles()` and the other function names with empty parentheses. A context name and a callable with that name are distinct. The [call contracts](../expression_limits/README.md) check the argument counts independently.

The legacy `job-outputs` definition supplies `matrix` at the mapping. The comparison definition supplies no local requirements at that point. Both have child definitions with their own requirements. The action manifest's container environment declares only `inputs`. A declaration records which values can be used, without implying that a token reads any of them.
