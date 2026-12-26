# Template property lookup

[Named fields](../template_fields/README.md) are searched within their own mapping. The SDK creates an ordinal dictionary, so `run` can match a run-step property and `RUN` cannot. Neither key selects a property of the uses-step mapping. The guard checks the complete field list and order per owner against the JSON resources. It rejects inheritance in these reachable declarations. A future inherited mapping would need a lookup proof across parents.

This is the named part of the lookup. A missing name can still select a [loose key and value](../template_nodes/README.md) in a schema that permits them. Duplicate handling is separate and uses a case-insensitive set.
