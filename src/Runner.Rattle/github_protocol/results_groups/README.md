# Grouping the workflow step updates

The Results client filters the copied batch before grouping.
Only the exact .NET ordinal spelling `Task` participates. Each group uses
the nullable parent GUID as a key. A missing parent produces the empty
job backend ID. It differs from a present all-zero GUID. The plan ID is
the run backend ID for every group.

The three loop invariants establish the first occurrence of a parent
among Task rows, the enumeration order of distinct keys, and the full
row sequence in each group. These functions use opaque GUID identities
and record handles. A repeated record handle stays in the group each
time it occurs. This is the SDK view after any merging in the timeline
queue. A null list element can throw during enumeration before any
group is yielded. The functions take successfully read records.

This decomposition describes the observable ordering of LINQ
`GroupBy`. It prescribes neither a hash table nor a sorting algorithm
for the runner. The [publication rules](../publication/README.md)
cover the plan ID and parent string representation.
