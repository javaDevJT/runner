# Reading a decoded JSON object

The proof connects [the two readers](../json_object/README.md) to
ordinary expression access. A string key selects its stored entry by
case-insensitive identity. A wildcard emits all stored values in order,
including nulls. The returned pair models two independent observations
of a single dictionary. No additional read occurs at runtime.

The induction starts at an arbitrary table. Updating an existing row
changes only its value, and inserting a new one appends an entry. For
any property class, lookup after all ordinary writes returns the last
matching value from the **JObject enumeration**. That enumeration has
already merged exact duplicates. In the optional strict reader the first
match always wins, even when its value is null. A separate induction
proves wildcard order for every list of decoded entries.

Value ID zero can represent null in the examples. An absent key and a
present null are different lookup results, even when subsequent
expression evaluation displays both as an empty string.
